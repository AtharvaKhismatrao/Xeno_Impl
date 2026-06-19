"""Read-only configuration endpoints (countries, currencies, dataset templates).

These power the UI dropdowns and document exactly which rules are applied, so
the "configurable country codes" are transparent to the client.
"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException
from fastapi.responses import PlainTextResponse

from ..countries import load_countries, load_currencies
from ..sample_data import get_sample
from ..templates import load_templates

router = APIRouter(prefix="/config", tags=["config"])


@router.get("/countries")
def list_countries() -> list[dict]:
    return [
        {
            "iso2": c.iso2,
            "name": c.name,
            "dialing_code": c.dialing_code,
            "national_lengths": list(c.national_lengths),
            "example": c.example,
        }
        for c in sorted(load_countries().values(), key=lambda c: c.name)
    ]


@router.get("/currencies")
def list_currencies() -> dict:
    return load_currencies()


@router.get("/sample/{dataset_type}", response_class=PlainTextResponse)
def get_sample_csv(dataset_type: str) -> str:
    """Return a small, deliberately-dirty sample CSV for instant demoing."""
    csv_text = get_sample(dataset_type)
    if csv_text is None:
        raise HTTPException(404, f"No sample for dataset '{dataset_type}'")
    return csv_text


@router.get("/templates")
def list_templates() -> list[dict]:
    out = []
    for t in load_templates().values():
        out.append(
            {
                "key": t.key,
                "label": t.label,
                "description": t.description,
                "primary_key": t.primary_key,
                "fields": [
                    {
                        "name": f.name,
                        "label": f.label,
                        "type": f.type,
                        "required": f.required,
                        "unique": f.unique,
                        "rules": f.rules,
                    }
                    for f in t.fields
                ],
            }
        )
    return out
