"""Storage abstraction.

A thin wrapper over the filesystem so the rest of the app never hard-codes
paths. Swap this class for an S3/GCS-backed implementation in production without
touching the pipeline or routers (same method surface).
"""
from __future__ import annotations

import shutil
from pathlib import Path
from typing import BinaryIO

from .config import settings


class LocalStorage:
    def __init__(self, root: Path):
        self.root = Path(root)
        self.jobs_root = self.root / "jobs"
        self.jobs_root.mkdir(parents=True, exist_ok=True)

    def job_dir(self, job_id: str) -> Path:
        d = self.jobs_root / job_id
        d.mkdir(parents=True, exist_ok=True)
        return d

    def save_upload(
        self,
        job_id: str,
        src: BinaryIO,
        filename: str = "input.csv",
        max_bytes: int | None = None,
    ) -> Path:
        dest = self.job_dir(job_id) / "input.csv"
        written = 0
        with open(dest, "wb") as out:
            while True:
                chunk = src.read(1024 * 1024)
                if not chunk:
                    break
                written += len(chunk)
                if max_bytes is not None and written > max_bytes:
                    out.close()
                    dest.unlink(missing_ok=True)
                    raise ValueError(f"Upload exceeds the configured limit of {max_bytes} bytes")
                out.write(chunk)
        return dest

    def cleaned_dir(self, job_id: str) -> Path:
        return self.job_dir(job_id) / "cleaned"

    def path(self, job_id: str, *parts: str) -> Path:
        return self.job_dir(job_id).joinpath(*parts)

    def delete_job(self, job_id: str) -> None:
        shutil.rmtree(self.jobs_root / job_id, ignore_errors=True)


storage = LocalStorage(settings.storage_dir)
