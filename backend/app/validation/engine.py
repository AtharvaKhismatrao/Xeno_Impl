"""Row-level orchestration of the validators against a dataset template."""
from __future__ import annotations

from ..countries import Country, get_country
from ..templates import DatasetTemplate, FieldDef
from . import validators as V
from .issues import Issue, RowResult, Severity


def analyze_header(template: DatasetTemplate, fieldnames: list[str] | None) -> tuple[list[str], list[str]]:
    """Return (missing_columns, extra_columns) comparing input header to template."""
    present = set(fieldnames or [])
    expected = set(template.field_names)
    missing = [c for c in template.field_names if c not in present]
    extra = [c for c in (fieldnames or []) if c not in expected]
    return missing, extra


def required_columns_missing(template: DatasetTemplate, fieldnames: list[str] | None) -> list[str]:
    present = set(fieldnames or [])
    return [f.name for f in template.fields if f.required and f.name not in present]


def _resolve_country(field: FieldDef, row: dict, default_country: str) -> Country | None:
    """Resolve the country for a phone field: per-row column → field default → global."""
    cf = field.rules.get("country_field")
    if cf:
        raw = row.get(cf)
        if raw:
            country = get_country(str(raw).strip())
            if country is not None:
                return country
    return get_country(field.rules.get("default_country") or default_country)


def _dispatch(field: FieldDef, value: str, row: dict, default_country: str):
    t = field.type
    r = field.rules
    if t == "string":
        return V.clean_string(value, r)
    if t == "integer":
        return V.validate_integer(value, r)
    if t == "decimal":
        return V.validate_decimal(value, r)
    if t == "email":
        return V.validate_email(value, r)
    if t == "phone":
        return V.validate_phone(value, _resolve_country(field, row, default_country), r)
    if t == "date":
        return V.validate_date(value, r, with_time=False)
    if t == "datetime":
        return V.validate_date(value, r, with_time=True)
    if t == "enum":
        return V.validate_enum(value, r)
    if t == "boolean":
        return V.validate_boolean(value, r)
    if t == "currency_code":
        return V.validate_currency_code(value, r)
    if t == "country_code":
        return V.validate_country_code(value, r)
    return value, []


def validate_row(
    row: dict,
    template: DatasetTemplate,
    default_country: str = "IN",
    seen_unique: dict[str, set] | None = None,
    row_number: int = 1,
) -> RowResult:
    """Validate and clean a single record against the template.

    ``seen_unique`` is a mutable map of {field_name: set(values)} maintained by
    the caller across the whole file so duplicates can be detected in a single
    streaming pass (bounded memory: only keys are held, not full rows).
    """
    seen_unique = seen_unique if seen_unique is not None else {}
    issues: list[Issue] = []
    cleaned: dict[str, str] = {}

    for field in template.fields:
        raw = row.get(field.name)
        raw = "" if raw is None else str(raw)
        stripped = raw.strip()

        if stripped == "":
            placeholder = field.rules.get("empty_placeholder", "")
            cleaned[field.name] = placeholder
            if field.required:
                issues.append(Issue(row_number, field.name, "required",
                                    Severity.ERROR, "Missing required value", raw))
            elif placeholder:
                issues.append(Issue(row_number, field.name, "field.placeholder",
                                    Severity.INFO, f"Filled empty value with {placeholder}", raw))
            continue

        value, violations = _dispatch(field, stripped, row, default_country)
        cleaned[field.name] = value
        for severity, rule, message in violations:
            issues.append(Issue(row_number, field.name, rule, severity, message, raw))

    # Duplicate / uniqueness detection (primary keys and any unique field).
    for field in template.fields:
        if not field.unique:
            continue
        value = cleaned.get(field.name, "")
        if value == "":
            continue
        seen = seen_unique.setdefault(field.name, set())
        if value in seen:
            issues.append(Issue(row_number, field.name, "duplicate", Severity.ERROR,
                                f"Duplicate {field.label} '{value}'", value))
        else:
            seen.add(value)

    return RowResult(row=row_number, cleaned=cleaned, issues=issues)
