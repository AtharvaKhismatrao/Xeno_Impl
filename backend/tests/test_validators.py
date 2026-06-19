"""Unit tests for field-level validators (the country-aware rules)."""
from app.countries import get_country
from app.validation import validators as V
from app.validation.issues import Severity


def _has_error(violations):
    return any(s is Severity.ERROR for s, _, _ in violations)


# ---------------- phone (the headline feature) ----------------
def test_phone_india_plain_10_digits():
    cleaned, v = V.validate_phone("9876543210", get_country("IN"), {})
    assert cleaned == "+919876543210"
    assert not _has_error(v)


def test_phone_india_strips_plus_country_code_and_spaces():
    cleaned, v = V.validate_phone("+91 98765 43210", get_country("IN"), {})
    assert cleaned == "+919876543210"
    assert not _has_error(v)


def test_phone_india_strips_leading_trunk_zero():
    cleaned, v = V.validate_phone("09834699453", get_country("IN"), {})
    assert cleaned == "+919834699453"
    assert not _has_error(v)


def test_phone_singapore_8_digits():
    cleaned, v = V.validate_phone("91234567", get_country("SG"), {})
    assert cleaned == "+6591234567"
    assert not _has_error(v)


def test_phone_wrong_length_is_error():
    _, v = V.validate_phone("12345", get_country("IN"), {})
    assert _has_error(v)
    assert any(rule == "phone.length" for _, rule, _ in v)


def test_phone_letters_rejected():
    _, v = V.validate_phone("98ABC43210", get_country("IN"), {})
    assert _has_error(v)


def test_phone_unknown_country_errors():
    _, v = V.validate_phone("9876543210", None, {})
    assert _has_error(v)


# ---------------- email ----------------
def test_email_valid_lowercased():
    cleaned, v = V.validate_email("John.Doe@Example.COM", {})
    assert cleaned == "john.doe@example.com"
    assert not _has_error(v)


def test_email_invalid():
    _, v = V.validate_email("not-an-email", {})
    assert _has_error(v)


# ---------------- dates ----------------
def test_date_iso_accepted():
    cleaned, v = V.validate_date("2024-06-11", {"formats": ["%Y-%m-%d"]}, with_time=False)
    assert cleaned == "2024-06-11"
    assert not _has_error(v)


def test_date_alt_format_normalised():
    cleaned, v = V.validate_date("11/06/2024", {"formats": ["%d/%m/%Y"]}, with_time=False)
    assert cleaned == "2024-06-11"


def test_date_invalid_format_error():
    _, v = V.validate_date("2024-13-45", {"formats": ["%Y-%m-%d"]}, with_time=False)
    assert _has_error(v)


def test_date_future_rejected_when_disallowed():
    _, v = V.validate_date("2099-01-01", {"formats": ["%Y-%m-%d"], "allow_future": False}, with_time=False)
    assert any(rule == "date.future" for _, rule, _ in v)


# ---------------- numbers ----------------
def test_integer_strips_trailing_dot_zero():
    cleaned, v = V.validate_integer("251212.0", {})
    assert cleaned == "251212"


def test_decimal_min_violation():
    _, v = V.validate_decimal("-5", {"min": 0.01})
    assert any(rule == "decimal.min" for _, rule, _ in v)


def test_decimal_quantize():
    cleaned, _ = V.validate_decimal("1299.5", {"decimals": 2})
    assert cleaned == "1299.50"


# ---------------- enum / codes ----------------
def test_enum_case_insensitive_normalises():
    cleaned, v = V.validate_enum("card", {"values": ["CARD", "UPI"], "uppercase": True})
    assert cleaned == "CARD"
    assert not _has_error(v)


def test_enum_invalid():
    _, v = V.validate_enum("bitcoin", {"values": ["CARD", "UPI"]})
    assert _has_error(v)


def test_currency_code_valid_and_invalid():
    assert V.validate_currency_code("inr", {})[0] == "INR"
    assert _has_error(V.validate_currency_code("XYZ", {})[1])


def test_country_code_valid_and_invalid():
    assert V.validate_country_code("sg", {})[0] == "SG"
    assert _has_error(V.validate_country_code("ZZ", {})[1])
