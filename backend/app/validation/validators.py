"""Field-level validators and cleaners.

Each validator takes a *non-empty, stripped* raw string plus the field's rule
dict and returns ``(cleaned_value, violations)`` where ``violations`` is a list
of ``(Severity, rule_code, message)`` tuples. Empty/required handling happens in
the engine before these are called.
"""
from __future__ import annotations

import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from ..countries import Country, get_country, is_valid_currency, load_currencies
from .issues import Severity, Violation

EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
_WS_RE = re.compile(r"\s+")
_NON_DIGIT_RE = re.compile(r"\D")
_BOOL_TRUE = {"true", "yes", "y", "1", "t"}
_BOOL_FALSE = {"false", "no", "n", "0", "f"}


# --------------------------------------------------------------------------- #
# String                                                                      #
# --------------------------------------------------------------------------- #
def clean_string(raw: str, rules: dict) -> tuple[str, list[Violation]]:
    violations: list[Violation] = []
    value = raw
    if rules.get("collapse_whitespace"):
        value = _WS_RE.sub(" ", value).strip()
    if rules.get("uppercase"):
        value = value.upper()
    elif rules.get("lowercase"):
        value = value.lower()
    elif rules.get("title_case"):
        value = value.title()

    min_len, max_len = rules.get("min_length"), rules.get("max_length")
    if min_len is not None and len(value) < min_len:
        violations.append((Severity.ERROR, "string.min_length",
                           f"Too short (min {min_len} chars)"))
    if max_len is not None and len(value) > max_len:
        violations.append((Severity.WARNING, "string.max_length",
                           f"Longer than {max_len} chars; consider trimming"))

    regex = rules.get("regex")
    if regex and not re.match(regex, value):
        sev = Severity.WARNING if rules.get("regex_severity") == "warning" else Severity.ERROR
        violations.append((sev, "string.regex", f"Does not match pattern {regex}"))

    if value != raw and not violations:
        violations.append((Severity.INFO, "string.normalised", "Whitespace/case normalised"))
    return value, violations


# --------------------------------------------------------------------------- #
# Numbers                                                                      #
# --------------------------------------------------------------------------- #
def validate_integer(raw: str, rules: dict) -> tuple[str, list[Violation]]:
    violations: list[Violation] = []
    cleaned = raw.replace(",", "").strip()
    # Tolerate spreadsheet artefacts like "251212.0".
    if re.fullmatch(r"-?\d+\.0+", cleaned):
        cleaned = cleaned.split(".")[0]
        violations.append((Severity.INFO, "integer.normalised", "Dropped trailing .0"))
    if not re.fullmatch(r"-?\d+", cleaned):
        return raw, [(Severity.ERROR, "integer.format", f"'{raw}' is not a whole number")]
    ivalue = int(cleaned)
    _range_check(ivalue, rules, violations, "integer")
    return str(ivalue), violations


def validate_decimal(raw: str, rules: dict) -> tuple[str, list[Violation]]:
    violations: list[Violation] = []
    # Strip currency symbols, spaces and thousands separators.
    cleaned = re.sub(r"[^\d.\-]", "", raw.replace(",", ""))
    try:
        dvalue = Decimal(cleaned)
    except (InvalidOperation, ValueError):
        return raw, [(Severity.ERROR, "decimal.format", f"'{raw}' is not a valid number")]
    _range_check(dvalue, rules, violations, "decimal")
    decimals = rules.get("decimals")
    if decimals is not None:
        quant = Decimal(10) ** -decimals
        dvalue = dvalue.quantize(quant)
    out = format(dvalue, "f")
    if out != raw and not any(s is Severity.ERROR for s, _, _ in violations):
        violations.append((Severity.INFO, "decimal.normalised", "Number normalised"))
    return out, violations


def _range_check(value, rules: dict, violations: list[Violation], prefix: str) -> None:
    lo, hi = rules.get("min"), rules.get("max")
    if lo is not None:
        bound = Decimal(str(lo)) if isinstance(value, Decimal) else lo
        if value < bound:
            violations.append((Severity.ERROR, f"{prefix}.min", f"Below minimum {lo}"))
    if hi is not None:
        bound = Decimal(str(hi)) if isinstance(value, Decimal) else hi
        if value > bound:
            violations.append((Severity.ERROR, f"{prefix}.max", f"Above maximum {hi}"))


# --------------------------------------------------------------------------- #
# Email                                                                        #
# --------------------------------------------------------------------------- #
def validate_email(raw: str, rules: dict) -> tuple[str, list[Violation]]:
    value = raw.strip()
    if rules.get("lowercase", True):
        value = value.lower()
    if not EMAIL_RE.match(value):
        return raw, [(Severity.ERROR, "email.format", f"'{raw}' is not a valid email address")]
    violations: list[Violation] = []
    if value != raw:
        violations.append((Severity.INFO, "email.normalised", "Lower-cased / trimmed"))
    return value, violations


# --------------------------------------------------------------------------- #
# Phone (country-driven)                                                        #
# --------------------------------------------------------------------------- #
def validate_phone(raw: str, country: Country | None, rules: dict) -> tuple[str, list[Violation]]:
    if country is None:
        return raw, [(Severity.ERROR, "phone.country",
                      "Cannot validate phone: country is unknown/unsupported")]

    had_plus = raw.strip().startswith("+")
    digits = _NON_DIGIT_RE.sub("", raw)
    if not digits:
        return raw, [(Severity.ERROR, "phone.format", "No digits found in phone number")]

    candidate = _strip_country_and_trunk(digits, country, had_plus)

    violations: list[Violation] = []
    if len(candidate) not in country.national_lengths:
        expected = "/".join(str(n) for n in country.national_lengths)
        return raw, [(Severity.ERROR, "phone.length",
                      f"{country.name} numbers need {expected} digits, got {len(candidate)} "
                      f"(e.g. {country.example})")]
    if country.national_regex and not re.match(country.national_regex, candidate):
        return raw, [(Severity.ERROR, "phone.format",
                      f"'{raw}' is not a valid {country.name} number (e.g. {country.example})")]

    e164 = f"{country.dialing_code}{candidate}"
    if e164 != raw:
        violations.append((Severity.INFO, "phone.normalised", f"Normalised to {e164}"))
    return e164, violations


def _strip_country_and_trunk(digits: str, country: Country, had_plus: bool) -> str:
    dc = country.digits_dialing_code
    candidate = digits
    # Strip international dialing code when the value is explicitly international
    # (leading +) or stripping yields a valid national length.
    if dc and candidate.startswith(dc):
        remainder = candidate[len(dc):]
        if had_plus or (len(candidate) not in country.national_lengths
                        and len(remainder) in country.national_lengths):
            candidate = remainder
    # Strip a national trunk prefix (e.g. leading 0) when that yields a valid length.
    trunk = country.trunk_prefix
    if trunk and candidate.startswith(trunk):
        remainder = candidate[len(trunk):]
        if len(candidate) not in country.national_lengths and len(remainder) in country.national_lengths:
            candidate = remainder
    return candidate


# --------------------------------------------------------------------------- #
# Dates & datetimes                                                            #
# --------------------------------------------------------------------------- #
def validate_date(raw: str, rules: dict, with_time: bool) -> tuple[str, list[Violation]]:
    formats = rules.get("formats") or (
        ["%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S"] if with_time else ["%Y-%m-%d"]
    )
    parsed: datetime | None = None
    for fmt in formats:
        try:
            parsed = datetime.strptime(raw.strip(), fmt)
            break
        except ValueError:
            continue
    if parsed is None:
        return raw, [(Severity.ERROR, "date.format",
                      f"'{raw}' does not match accepted formats: {', '.join(formats)}")]

    violations: list[Violation] = []
    now = datetime.now()
    if rules.get("allow_future", True) is False and parsed > now:
        violations.append((Severity.ERROR, "date.future", "Date is in the future"))

    _date_bound(parsed, rules.get("min"), with_time, "min", "before", violations)
    _date_bound(parsed, rules.get("max"), with_time, "max", "after", violations)

    canonical = parsed.strftime("%Y-%m-%dT%H:%M:%S" if with_time else "%Y-%m-%d")
    if canonical != raw.strip():
        violations.append((Severity.INFO, "date.normalised", f"Normalised to {canonical}"))
    return canonical, violations


def _date_bound(parsed, bound, with_time, code, word, violations):
    if not bound:
        return
    try:
        ref = datetime.strptime(bound, "%Y-%m-%d %H:%M:%S" if with_time else "%Y-%m-%d")
    except ValueError:
        try:
            ref = datetime.strptime(bound, "%Y-%m-%d")
        except ValueError:
            return
    if (code == "min" and parsed < ref) or (code == "max" and parsed > ref):
        violations.append((Severity.ERROR, f"date.{code}", f"Date is {word} allowed bound {bound}"))


# --------------------------------------------------------------------------- #
# Enum / boolean / code types                                                  #
# --------------------------------------------------------------------------- #
def validate_enum(raw: str, rules: dict) -> tuple[str, list[Violation]]:
    values = rules.get("values", [])
    value = raw.strip()
    if rules.get("uppercase", True):
        value = value.upper()
    allowed = {v.upper(): v for v in values} if rules.get("uppercase", True) else {v: v for v in values}
    if value not in allowed:
        return raw, [(Severity.ERROR, "enum.invalid",
                      f"'{raw}' not in allowed values: {', '.join(values)}")]
    canonical = allowed[value]
    violations = [] if canonical == raw else [(Severity.INFO, "enum.normalised", f"Normalised to {canonical}")]
    return canonical, violations


def validate_boolean(raw: str, rules: dict) -> tuple[str, list[Violation]]:
    v = raw.strip().lower()
    if v in _BOOL_TRUE:
        return "true", ([] if raw == "true" else [(Severity.INFO, "boolean.normalised", "Normalised to true")])
    if v in _BOOL_FALSE:
        return "false", ([] if raw == "false" else [(Severity.INFO, "boolean.normalised", "Normalised to false")])
    return raw, [(Severity.ERROR, "boolean.format", f"'{raw}' is not a recognised boolean")]


def validate_currency_code(raw: str, rules: dict) -> tuple[str, list[Violation]]:
    value = raw.strip().upper()
    if not is_valid_currency(value):
        return raw, [(Severity.ERROR, "currency.invalid",
                      f"'{raw}' is not a supported ISO-4217 currency code")]
    return value, ([] if value == raw else [(Severity.INFO, "currency.normalised", f"Normalised to {value}")])


def validate_country_code(raw: str, rules: dict) -> tuple[str, list[Violation]]:
    value = raw.strip().upper()
    if get_country(value) is None:
        return raw, [(Severity.ERROR, "country.invalid",
                      f"'{raw}' is not a supported country code")]
    return value, ([] if value == raw else [(Severity.INFO, "country.normalised", f"Normalised to {value}")])
