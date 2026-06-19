"""Job execution service — bridges the HTTP layer, the DB and the pipeline.

``run_job`` is dispatched as a FastAPI background task. For a production-scale
deployment this same function would be a Celery/RQ task behind a Redis broker
(see docs/ARCHITECTURE.md); the signature is intentionally broker-agnostic.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from .config import settings
from .database import SessionLocal
from .models import Job
from .processing.pipeline import process_file
from .storage import storage
from .templates import get_template


def run_job(job_id: str) -> None:
    db = SessionLocal()
    try:
        job = db.get(Job, job_id)
        if job is None:
            return
        job.status = "processing"
        db.commit()

        template = get_template(job.dataset_type)
        if template is None:
            job.status = "failed"
            job.error = f"Unknown dataset type '{job.dataset_type}'"
            job.completed_at = datetime.now(timezone.utc)
            db.commit()
            return

        def progress(processed: int, valid: int, invalid: int) -> None:
            job.total_rows = processed
            job.valid_rows = valid
            job.invalid_rows = invalid
            db.commit()

        col_map: dict[str, str] | None = None
        if job.column_map_json:
            col_map = json.loads(job.column_map_json)

        summary = process_file(
            input_path=Path(job.input_path),
            out_dir=storage.job_dir(job_id),
            template=template,
            default_country=job.default_country,
            chunk_size=job.chunk_size,
            max_preview_issues=settings.max_preview_issues,
            progress_cb=progress,
            column_map=col_map,
        )

        totals = summary["totals"]
        job.total_rows = totals["total_rows"]
        job.valid_rows = totals["valid_rows"]
        job.invalid_rows = totals["invalid_rows"]
        job.rows_with_warnings = totals["rows_with_warnings"]
        job.quality_score = totals["quality_score"]
        job.num_chunks = summary["chunks"]["count"]
        job.summary_json = json.dumps(summary, ensure_ascii=False)
        job.status = summary.get("status", "completed")
        job.error = summary.get("error")
        job.completed_at = datetime.now(timezone.utc)
        db.commit()
    except Exception as exc:  # noqa: BLE001 - surface any failure to the user
        db.rollback()
        job = db.get(Job, job_id)
        if job is not None:
            job.status = "failed"
            job.error = f"{type(exc).__name__}: {exc}"
            job.completed_at = datetime.now(timezone.utc)
            db.commit()
    finally:
        db.close()
