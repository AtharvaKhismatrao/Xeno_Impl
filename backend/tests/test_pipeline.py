"""End-to-end pipeline tests over an in-memory CSV."""
from pathlib import Path

from app.processing.pipeline import process_file
from app.templates import get_template

ORDERS_CSV = """order_id,customer_id,country,phone_number,order_date,amount,currency,payment_mode,status
ORD1001,1,IN,9876543210,2024-06-11 10:30:00,1299.50,INR,UPI,DELIVERED
ORD1002,2,SG,+65 9123 4567,2024-06-12 11:00:00,89.00,SGD,card,PAID
ORD1003,3,IN,12345,2024-13-45 99:99:99,-5,XYZ,BITCOIN,UNKNOWN
ORD1001,4,IN,09834699453,11/06/2024 09:15,500,INR,cod,created
ORD1004,,US,4155552671,2024-06-15,250.00,USD,WALLET,SHIPPED
"""


def _run(tmp_path, csv_text, chunk_size=2):
    inp = tmp_path / "in.csv"
    inp.write_text(csv_text, encoding="utf-8")
    return process_file(inp, tmp_path / "out", get_template("orders"),
                        default_country="IN", chunk_size=chunk_size)


def test_pipeline_counts(tmp_path):
    s = _run(tmp_path, ORDERS_CSV)
    assert s["status"] == "completed"
    t = s["totals"]
    assert t["total_rows"] == 5
    assert t["valid_rows"] == 2          # ORD1001 + ORD1002
    assert t["invalid_rows"] == 3        # bad row, duplicate ORD1001, missing customer_id
    assert 0 < t["quality_score"] <= 100


def test_pipeline_writes_cleaned_chunks_and_rejects(tmp_path):
    s = _run(tmp_path, ORDERS_CSV, chunk_size=1)
    # 2 valid rows, chunk size 1 -> 2 chunk files
    assert s["chunks"]["count"] == 2
    cleaned_dir = tmp_path / "out" / "cleaned"
    assert len(list(cleaned_dir.glob("cleaned_part_*.csv"))) == 2
    assert (tmp_path / "out" / "rejected_rows.csv").exists()
    assert (tmp_path / "out" / "validation_report.json").exists()
    assert (tmp_path / "out" / "bundle.zip").exists()


def test_pipeline_counts_warning_rows_even_when_rejected(tmp_path):
    csv_text = """order_id,customer_id,country,phone_number,order_date,amount,currency,payment_mode,status
BAD1001,1,IN,9876543210,2024-06-11 10:30:00,1299.50,INR,UPI,DELIVERED
BAD1002,2,IN,9876543210,2024-06-12 11:00:00,-5,INR,UPI,PAID
"""
    s = _run(tmp_path, csv_text, chunk_size=100)
    assert s["totals"]["total_rows"] == 2
    assert s["totals"]["valid_rows"] == 1
    assert s["totals"]["invalid_rows"] == 1
    assert s["totals"]["rows_with_warnings"] == 2


def test_pipeline_normalises_phone_in_output(tmp_path):
    _run(tmp_path, ORDERS_CSV, chunk_size=100)
    out = (tmp_path / "out" / "cleaned" / "cleaned_part_001.csv").read_text(encoding="utf-8")
    assert "+919876543210" in out
    assert "+6591234567" in out


def test_pipeline_missing_required_column_fails_gracefully(tmp_path):
    bad = "order_id,customer_id\nORD1,1\n"
    s = _run(tmp_path, bad)
    assert s["status"] == "failed"
    assert "missing" in s["error"].lower()
