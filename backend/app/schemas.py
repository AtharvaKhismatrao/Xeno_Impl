"""Pydantic response schemas (used for OpenAPI docs and config endpoints)."""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel


class FieldOut(BaseModel):
    name: str
    label: str
    type: str
    required: bool
    unique: bool
    rules: dict[str, Any] = {}


class TemplateOut(BaseModel):
    key: str
    label: str
    description: str
    primary_key: str | None
    fields: list[FieldOut]


class CountryOut(BaseModel):
    iso2: str
    name: str
    dialing_code: str
    national_lengths: list[int]
    example: str


class JobOut(BaseModel):
    id: str
    filename: str
    dataset_type: str
    default_country: str
    chunk_size: int
    status: str
    total_rows: int
    valid_rows: int
    invalid_rows: int
    rows_with_warnings: int
    quality_score: float
    num_chunks: int
    error: str | None = None
    created_at: str | None = None
    completed_at: str | None = None


class JobDetail(JobOut):
    summary: dict[str, Any] | None = None
