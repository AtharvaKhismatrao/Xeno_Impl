"""Tests for output chunking (rotation, no empty trailing part, concat)."""
import csv
import io

from app.processing.chunking import ChunkedCsvWriter, concatenate_parts


def _write(tmp_path, n, chunk_size):
    w = ChunkedCsvWriter(tmp_path, "cleaned", ["id", "val"], chunk_size)
    for i in range(n):
        w.write({"id": i, "val": f"v{i}"})
    w.close()
    return w


def test_chunk_rotation_counts(tmp_path):
    w = _write(tmp_path, 5, 2)            # 5 rows, size 2 -> 2 + 2 + 1
    assert len(w.parts) == 3
    assert w.total_rows == 5
    rows_per = [sum(1 for _ in csv.DictReader(open(p, encoding="utf-8"))) for p in w.parts]
    assert rows_per == [2, 2, 1]


def test_exact_multiple_has_no_empty_trailing_part(tmp_path):
    w = _write(tmp_path, 4, 2)            # exact multiple -> exactly 2 parts
    assert len(w.parts) == 2


def test_no_rows_creates_no_parts(tmp_path):
    w = _write(tmp_path, 0, 50)
    assert w.parts == []


def test_concatenate_keeps_single_header(tmp_path):
    w = _write(tmp_path, 5, 2)
    buf = io.StringIO()
    concatenate_parts(w.parts, buf)
    lines = buf.getvalue().strip().splitlines()
    assert lines[0] == "id,val"
    assert sum(1 for ln in lines if ln == "id,val") == 1   # header appears once
    assert len(lines) == 1 + 5                              # header + 5 data rows
