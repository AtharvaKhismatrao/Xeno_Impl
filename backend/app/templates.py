"""Dataset templates: declarative schemas that drive the validation engine.

A template is just data (``data/dataset_templates.json``). Adding a new dataset
type or tweaking a rule is a config change, not a code change.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from functools import lru_cache

from .config import DATA_DIR

# Field types understood by the validation engine.
FIELD_TYPES = {
    "string",
    "integer",
    "decimal",
    "email",
    "phone",
    "date",
    "datetime",
    "enum",
    "boolean",
    "currency_code",
    "country_code",
}


@dataclass(frozen=True)
class FieldDef:
    name: str
    label: str
    type: str
    required: bool = False
    unique: bool = False
    rules: dict = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.type not in FIELD_TYPES:
            raise ValueError(f"Unknown field type '{self.type}' for field '{self.name}'")


@dataclass(frozen=True)
class DatasetTemplate:
    key: str
    label: str
    description: str
    primary_key: str | None
    fields: tuple[FieldDef, ...]

    @property
    def field_names(self) -> list[str]:
        return [f.name for f in self.fields]

    def field(self, name: str) -> FieldDef | None:
        for f in self.fields:
            if f.name == name:
                return f
        return None


@lru_cache
def load_templates() -> dict[str, DatasetTemplate]:
    with open(DATA_DIR / "dataset_templates.json", encoding="utf-8") as fh:
        raw = json.load(fh)
    templates: dict[str, DatasetTemplate] = {}
    for key, t in raw.items():
        fields = tuple(
            FieldDef(
                name=f["name"],
                label=f.get("label", f["name"]),
                type=f["type"],
                required=f.get("required", False),
                unique=f.get("unique", False),
                rules=f.get("rules", {}),
            )
            for f in t["fields"]
        )
        templates[key] = DatasetTemplate(
            key=t["key"],
            label=t["label"],
            description=t.get("description", ""),
            primary_key=t.get("primary_key"),
            fields=fields,
        )
    return templates


def get_template(key: str) -> DatasetTemplate | None:
    return load_templates().get(key)
