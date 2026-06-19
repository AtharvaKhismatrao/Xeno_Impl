"""Upload endpoint — accepts a CSV, creates a job, dispatches async processing."""
from __future__ import annotations

from fastapi import (APIRouter, BackgroundTasks, Depends, File, Form, HTTPException,
                     UploadFile)
from sqlalchemy.orm import Session

from ..config import settings
from ..countries import get_country
from ..database import get_db
from ..models import Job
from ..services import run_job
from ..storage import storage
from ..templates import get_template

router = APIRouter(prefix="/uploads", tags=["uploads"])


@router.post("", status_code=201)
def create_upload(
    background: BackgroundTasks,
    file: UploadFile = File(...),
    dataset_type: str = Form(...),
    default_country: str = Form("IN"),
    chunk_size: int = Form(settings.default_chunk_size),
    column_map: str = Form(""),  # JSON string: {"csv_col": "template_col"}
    db: Session = Depends(get_db),
) -> dict:
    template = get_template(dataset_type)
    if template is None:
        raise HTTPException(400, f"Unknown dataset_type '{dataset_type}'")
    if not (file.filename or "").lower().endswith(".csv"):
        raise HTTPException(400, "Please upload a .csv file")
    if get_country(default_country) is None:
        raise HTTPException(400, f"Unsupported default_country '{default_country}'")

    chunk_size = max(1_000, min(int(chunk_size), 1_000_000))

    import json as _json
    column_map_json: str | None = None
    if column_map.strip():
        try:
            parsed = _json.loads(column_map)
            if not isinstance(parsed, dict):
                raise ValueError("column_map must be a JSON object")
            column_map_json = _json.dumps(parsed)
        except (ValueError, TypeError) as exc:
            raise HTTPException(400, f"Invalid column_map JSON: {exc}") from exc

    job = Job(
        filename=file.filename,
        dataset_type=dataset_type,
        default_country=default_country.upper(),
        chunk_size=chunk_size,
        column_map_json=column_map_json,
        status="queued",
    )
    db.add(job)
    db.commit()
    db.refresh(job)

    try:
        dest = storage.save_upload(
            job.id,
            file.file,
            file.filename,
            max_bytes=settings.max_upload_mb * 1024 * 1024,
        )
    except ValueError as exc:
        db.delete(job)
        db.commit()
        raise HTTPException(413, str(exc)) from exc

    job.input_path = str(dest)
    job.out_dir = str(storage.job_dir(job.id))
    db.commit()

    background.add_task(run_job, job.id)
    return job.to_dict()
