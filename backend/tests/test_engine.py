"""Tests for the row-level engine: dispatch, duplicates, per-row country."""
from app.templates import get_template
from app.validation.engine import validate_row


def test_valid_customer_row():
    t = get_template("customers")
    row = {"customer_id": "251212", "full_name": "shanaya  madan",
           "email": "A@B.COM", "phone_number": "7332867654",
           "city": "chennai", "signup_date": "2023-04-21"}
    r = validate_row(row, t, "IN", {}, 2)
    assert r.is_valid
    assert r.cleaned["phone_number"] == "+917332867654"
    assert r.cleaned["full_name"] == "Shanaya Madan"   # title-cased + whitespace collapsed
    assert r.cleaned["email"] == "a@b.com"


def test_missing_required_field_rejected():
    t = get_template("customers")
    row = {"customer_id": "1", "full_name": "X", "email": "", "phone_number": "",
           "city": "Delhi", "signup_date": "2023-01-01"}
    r = validate_row(row, t, "IN", {}, 2)
    assert not r.is_valid
    assert any(i.rule == "required" and i.column == "phone_number" for i in r.issues)


def test_optional_missing_email_is_ok():
    t = get_template("customers")
    row = {"customer_id": "1", "full_name": "Xy", "email": "", "phone_number": "9876543210",
           "city": "Delhi", "signup_date": "2023-01-01"}
    r = validate_row(row, t, "IN", {}, 2)
    assert r.is_valid


def test_duplicate_primary_key_detected():
    t = get_template("customers")
    seen = {}
    base = {"customer_id": "100", "full_name": "Ab", "email": "", "phone_number": "9876543210",
            "city": "Delhi", "signup_date": "2023-01-01"}
    r1 = validate_row(dict(base), t, "IN", seen, 2)
    r2 = validate_row(dict(base), t, "IN", seen, 3)
    assert r1.is_valid
    assert not r2.is_valid
    assert any(i.rule == "duplicate" for i in r2.issues)


def test_orders_per_row_country_drives_phone():
    t = get_template("orders")
    # Singapore row: 8-digit number must validate against SG, not the IN default.
    row = {"order_id": "ORD1002", "customer_id": "5", "country": "SG",
           "phone_number": "91234567", "order_date": "2024-06-12 11:00:00",
           "amount": "89.00", "currency": "SGD", "payment_mode": "card", "status": "PAID"}
    r = validate_row(row, t, "IN", {}, 2)
    assert r.is_valid, r.error_reasons
    assert r.cleaned["phone_number"] == "+6591234567"
    assert r.cleaned["payment_mode"] == "CARD"


def test_orders_bad_country_code_rejected():
    t = get_template("orders")
    row = {"order_id": "ORD1", "customer_id": "5", "country": "XX",
           "phone_number": "9925325117", "order_date": "2024-06-16 08:00:00",
           "amount": "75.00", "currency": "INR", "payment_mode": "COD", "status": "CANCELLED"}
    r = validate_row(row, t, "IN", {}, 2)
    assert not r.is_valid
    assert any(i.column == "country" for i in r.issues)
