"""Job status & result-download endpoints."""
from __future__ import annotations

import csv
from pathlib import Path

from openpyxl import Workbook
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse, StreamingResponse
from sqlalchemy import desc
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Job
from ..storage import storage

router = APIRouter(prefix="/jobs", tags=["jobs"])


def _get_job(db: Session, job_id: str) -> Job:
    job = db.get(Job, job_id)
    if job is None:
        raise HTTPException(404, "Job not found")
    return job


def _require_completed(job: Job) -> None:
    if job.status != "completed":
        raise HTTPException(409, f"Job is '{job.status}', outputs not ready")


@router.get("")
def list_jobs(db: Session = Depends(get_db), limit: int = Query(50, le=200)) -> list[dict]:
    jobs = db.query(Job).order_by(desc(Job.created_at)).limit(limit).all()
    return [j.to_dict() for j in jobs]


@router.get("/{job_id}")
def get_job(job_id: str, db: Session = Depends(get_db)) -> dict:
    return _get_job(db, job_id).to_dict(include_summary=True)


@router.delete("/{job_id}")
def delete_job(job_id: str, db: Session = Depends(get_db)) -> dict:
    job = _get_job(db, job_id)
    storage.delete_job(job_id)
    db.delete(job)
    db.commit()
    return {"deleted": job_id}


@router.get("/{job_id}/preview")
def preview_cleaned(job_id: str, db: Session = Depends(get_db),
                    rows: int = Query(20, le=200)) -> dict:
    """Return the first N cleaned rows so the UI can render a results table."""
    import csv

    job = _get_job(db, job_id)
    _require_completed(job)
    parts = sorted(storage.cleaned_dir(job_id).glob("cleaned_part_*.csv"))
    if not parts:
        return {"columns": [], "rows": []}
    out_rows: list[dict] = []
    with open(parts[0], "r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        for i, r in enumerate(reader):
            if i >= rows:
                break
            out_rows.append(r)
        columns = reader.fieldnames or []
    return {"columns": columns, "rows": out_rows}


@router.get("/{job_id}/download/cleaned")
def download_cleaned(job_id: str, db: Session = Depends(get_db)) -> StreamingResponse:
    job = _get_job(db, job_id)
    _require_completed(job)
    parts = sorted(storage.cleaned_dir(job_id).glob("cleaned_part_*.csv"))
    if not parts:
        raise HTTPException(404, "No cleaned rows were produced for this job")

    def stream():
        for idx, part in enumerate(parts):
            with open(part, "r", encoding="utf-8") as fh:
                for line_no, line in enumerate(fh):
                    if line_no == 0 and idx > 0:
                        continue  # single header across concatenated parts
                    yield line

    headers = {"Content-Disposition": f'attachment; filename="cleaned_{job_id}.csv"'}
    return StreamingResponse(stream(), media_type="text/csv", headers=headers)


@router.get("/{job_id}/download/excel")
def download_excel(job_id: str, db: Session = Depends(get_db)) -> FileResponse:
    job = _get_job(db, job_id)
    _require_completed(job)
    xlsx_path = storage.path(job_id, "cleaned.xlsx")
    if not xlsx_path.exists():
        _build_cleaned_workbook(job_id, xlsx_path)
    return FileResponse(
        xlsx_path,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        filename=f"cleaned_{job_id}.xlsx",
    )


@router.get("/{job_id}/download/chunk/{index}")
def download_chunk(job_id: str, index: int, db: Session = Depends(get_db)) -> FileResponse:
    job = _get_job(db, job_id)
    _require_completed(job)
    part = storage.cleaned_dir(job_id) / f"cleaned_part_{index:03d}.csv"
    if not part.exists():
        raise HTTPException(404, f"Chunk {index} not found")
    return FileResponse(part, media_type="text/csv", filename=part.name)


@router.get("/{job_id}/download/rejected")
def download_rejected(job_id: str, db: Session = Depends(get_db)) -> FileResponse:
    job = _get_job(db, job_id)
    _require_completed(job)
    path = storage.path(job_id, "rejected_rows.csv")
    if not path.exists() or job.invalid_rows == 0:
        raise HTTPException(404, "No rejected rows for this job")
    return FileResponse(path, media_type="text/csv", filename=f"rejected_{job_id}.csv")


@router.get("/{job_id}/download/report")
def download_report(job_id: str, db: Session = Depends(get_db)) -> FileResponse:
    job = _get_job(db, job_id)
    path = storage.path(job_id, "validation_report.json")
    if not path.exists():
        raise HTTPException(404, "Report not available")
    return FileResponse(path, media_type="application/json",
                        filename=f"validation_report_{job_id}.json")


@router.get("/{job_id}/download/bundle")
def download_bundle(job_id: str, db: Session = Depends(get_db)) -> FileResponse:
    job = _get_job(db, job_id)
    _require_completed(job)
    path = storage.path(job_id, "bundle.zip")
    if not path.exists():
        raise HTTPException(404, "Bundle not available")
    return FileResponse(path, media_type="application/zip",
                        filename=f"sentinel_results_{job_id}.zip")


def _build_cleaned_workbook(job_id: str, xlsx_path: Path) -> Path:
    parts = sorted(storage.cleaned_dir(job_id).glob("cleaned_part_*.csv"))
    if not parts:
        raise HTTPException(404, "No cleaned rows were produced for this job")

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Cleaned Data"

    widths: dict[int, int] = {}

    for part_index, part in enumerate(parts):
        with open(part, "r", encoding="utf-8", newline="") as fh:
            reader = csv.reader(fh)
            for row_index, row in enumerate(reader):
                if part_index > 0 and row_index == 0:
                    continue
                sheet.append(row)
                for col_index, value in enumerate(row, start=1):
                    widths[col_index] = max(widths.get(col_index, 0), len(str(value)))

    for col_index, width in widths.items():
        column_letter = sheet.cell(row=1, column=col_index).column_letter
        sheet.column_dimensions[column_letter].width = min(max(width + 2, 12), 28)

    workbook.save(xlsx_path)
    return xlsx_path
