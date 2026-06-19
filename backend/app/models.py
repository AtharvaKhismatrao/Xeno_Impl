"""ORM models. A single ``Job`` table tracks every validation run (audit trail)."""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, Float, Integer, String, Text

from .database import Base


def _uuid() -> str:
    return uuid.uuid4().hex


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Job(Base):
    __tablename__ = "jobs"

    id = Column(String(32), primary_key=True, default=_uuid)
    filename = Column(String(255), nullable=False)
    dataset_type = Column(String(50), nullable=False)
    default_country = Column(String(5), nullable=False, default="IN")
    chunk_size = Column(Integer, nullable=False, default=50_000)

    status = Column(String(20), nullable=False, default="queued", index=True)
    # queued -> processing -> completed | failed

    total_rows = Column(Integer, default=0)
    valid_rows = Column(Integer, default=0)
    invalid_rows = Column(Integer, default=0)
    rows_with_warnings = Column(Integer, default=0)
    quality_score = Column(Float, default=0.0)
    num_chunks = Column(Integer, default=0)

    error = Column(Text, nullable=True)
    summary_json = Column(Text, nullable=True)

    column_map_json = Column(Text, nullable=True)  # JSON {csv_col: template_col}

    input_path = Column(Text, nullable=True)
    out_dir = Column(Text, nullable=True)

    created_at = Column(DateTime(timezone=True), default=_utcnow)
    updated_at = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)
    completed_at = Column(DateTime(timezone=True), nullable=True)

    def to_dict(self, include_summary: bool = False) -> dict:
        data = {
            "id": self.id,
            "filename": self.filename,
            "dataset_type": self.dataset_type,
            "default_country": self.default_country,
            "chunk_size": self.chunk_size,
            "status": self.status,
            "total_rows": self.total_rows,
            "valid_rows": self.valid_rows,
            "invalid_rows": self.invalid_rows,
            "rows_with_warnings": self.rows_with_warnings,
            "quality_score": self.quality_score,
            "num_chunks": self.num_chunks,
            "error": self.error,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
        }
        if include_summary:
            data["summary"] = json.loads(self.summary_json) if self.summary_json else None
        return data
