"""Loading and access for the configurable country & currency registries.

The country registry is the single source of truth for phone-number rules.
Each country defines acceptable national-number lengths plus an optional regex,
so new countries can be supported purely by editing ``data/countries.json`` —
no code changes required (the "configurable country codes" requirement).
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache

from .config import DATA_DIR


@dataclass(frozen=True)
class Country:
    name: str
    iso2: str
    dialing_code: str            # e.g. "+91"
    trunk_prefix: str | None     # national trunk prefix to strip, e.g. "0"
    national_lengths: tuple[int, ...]
    national_regex: str | None
    example: str

    @property
    def digits_dialing_code(self) -> str:
        return self.dialing_code.lstrip("+")


@lru_cache
def load_countries() -> dict[str, Country]:
    with open(DATA_DIR / "countries.json", encoding="utf-8") as fh:
        raw = json.load(fh)
    countries: dict[str, Country] = {}
    for iso2, c in raw.items():
        countries[iso2.upper()] = Country(
            name=c["name"],
            iso2=c["iso2"],
            dialing_code=c["dialing_code"],
            trunk_prefix=c.get("trunk_prefix"),
            national_lengths=tuple(c["national_lengths"]),
            national_regex=c.get("national_regex"),
            example=c.get("example", ""),
        )
    return countries


@lru_cache
def load_currencies() -> dict[str, dict]:
    with open(DATA_DIR / "currencies.json", encoding="utf-8") as fh:
        return {k.upper(): v for k, v in json.load(fh).items()}


def get_country(iso2: str | None) -> Country | None:
    if not iso2:
        return None
    return load_countries().get(iso2.strip().upper())


def is_valid_currency(code: str) -> bool:
    return code.strip().upper() in load_currencies()
