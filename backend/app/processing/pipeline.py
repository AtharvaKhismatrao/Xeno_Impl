"""End-to-end streaming validation pipeline.

Reads the input CSV one row at a time, validates+cleans each row against the
template, streams valid rows into chunked output files and rejected rows into a
separate file, then writes a JSON report and a downloadable bundle. Memory stays
bounded (only de-duplication key sets and capped previews are held in RAM), so
the same code path handles a 100-row file or a multi-GB one.
"""
from __future__ import annotations

import csv
import json
import time
from collections import Counter
from pathlib import Path
from typing import Callable

from ..templates import DatasetTemplate
from ..validation.engine import analyze_header, required_columns_missing, validate_row
from ..validation.issues import Severity
from .chunking import ChunkedCsvWriter, build_bundle

ProgressCb = Callable[[int, int, int], None]  # processed, valid, invalid

# csv can choke on very wide cells; lift the field-size ceiling defensively.
csv.field_size_limit(10_000_000)


def process_file(
    input_path: Path,
    out_dir: Path,
    template: DatasetTemplate,
    default_country: str = "IN",
    chunk_size: int = 50_000,
    max_preview_issues: int = 500,
    progress_cb: ProgressCb | None = None,
    progress_every: int = 5_000,
    column_map: dict[str, str] | None = None,
) -> dict:
    """Process ``input_path`` and return a JSON-serialisable summary dict.

    ``column_map`` maps source CSV column names to template field names, e.g.
    ``{"Phone": "phone_number", "CustID": "customer_id"}``.  Unmapped columns
    are passed through unchanged.
    """
    out_dir = Path(out_dir)
    cleaned_dir = out_dir / "cleaned"
    cleaned_dir.mkdir(parents=True, exist_ok=True)
    rejected_path = out_dir / "rejected_rows.csv"
    report_path = out_dir / "validation_report.json"
    bundle_path = out_dir / "bundle.zip"

    _col_map: dict[str, str] = column_map or {}

    started = time.perf_counter()

    with open(input_path, "r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        raw_fieldnames: list[str] = list(reader.fieldnames or [])
        # Apply column mapping to derive the names seen by the validator
        effective_fieldnames = [_col_map.get(f, f) for f in raw_fieldnames]

        missing, extra = analyze_header(template, effective_fieldnames)
        fatal_missing = required_columns_missing(template, effective_fieldnames)

        if fatal_missing:
            summary = _empty_summary(template, default_country, chunk_size)
            summary.update(
                status="failed",
                error=f"Required column(s) missing from upload: {', '.join(fatal_missing)}",
                header={"missing": missing, "extra": extra,
                        "expected": template.field_names, "found": effective_fieldnames},
            )
            _write_report(report_path, summary)
            return summary

        cleaned_writer = ChunkedCsvWriter(cleaned_dir, "cleaned", template.field_names, chunk_size)
        rejected_fieldnames = effective_fieldnames + ["_row_number", "_error_reasons"]
        rejected_fh = open(rejected_path, "w", encoding="utf-8", newline="")
        rejected_writer = csv.DictWriter(rejected_fh, fieldnames=rejected_fieldnames,
                                         extrasaction="ignore")
        rejected_writer.writeheader()

        seen_unique: dict[str, set] = {}
        total = valid = invalid = rows_with_warnings = 0
        sev_counts: Counter = Counter()
        rule_counts: Counter = Counter()
        column_counts: Counter = Counter()
        preview: list[dict] = []

        for row_number, row in enumerate(reader, start=2):  # row 1 = header
            # Rename columns per the user-supplied mapping before validation
            if _col_map:
                row = {_col_map.get(k, k): v for k, v in row.items()}
            result = validate_row(row, template, default_country, seen_unique, row_number)
            total += 1

            has_warning = any(issue.severity is Severity.WARNING for issue in result.issues)
            for issue in result.issues:
                sev_counts[issue.severity.value] += 1
                rule_counts[issue.rule] += 1
                column_counts[issue.column] += 1
                if len(preview) < max_preview_issues:
                    preview.append(issue.as_dict())

            if has_warning:
                rows_with_warnings += 1

            if result.is_valid:
                cleaned_writer.write(result.cleaned)
                valid += 1
            else:
                invalid += 1
                rejected_writer.writerow(
                    {**row, "_row_number": row_number, "_error_reasons": result.error_reasons}
                )

            if progress_cb and total % progress_every == 0:
                progress_cb(total, valid, invalid)

        cleaned_writer.close()
        rejected_fh.close()

    if progress_cb:
        progress_cb(total, valid, invalid)

    elapsed = round(time.perf_counter() - started, 3)
    chunk_files = [
        {"name": p.name, "rows": None, "size_bytes": p.stat().st_size}
        for p in cleaned_writer.parts
    ]

    summary = {
        "status": "completed",
        "error": None,
        "dataset_type": template.key,
        "default_country": default_country,
        "chunk_size": chunk_size,
        "totals": {
            "total_rows": total,
            "valid_rows": valid,
            "invalid_rows": invalid,
            "rows_with_warnings": rows_with_warnings,
            "quality_score": round((valid / total) * 100, 1) if total else 0.0,
        },
        "chunks": {
            "count": len(cleaned_writer.parts),
            "rows_per_chunk": chunk_size,
            "files": chunk_files,
        },
        "issues_by_severity": dict(sev_counts),
        "issues_by_rule": dict(rule_counts.most_common(20)),
        "issues_by_column": dict(column_counts.most_common()),
        "header": {"missing": missing, "extra": extra,
                   "expected": template.field_names, "found": effective_fieldnames},
        "sample_issues": preview,
        "outputs": {
            "cleaned_chunks": [p.name for p in cleaned_writer.parts],
            "rejected_rows": rejected_path.name if invalid else None,
            "report": report_path.name,
            "bundle": bundle_path.name,
        },
        "processing_seconds": elapsed,
    }

    _write_report(report_path, summary)
    build_bundle(
        bundle_path,
        {
            **{f"cleaned/{p.name}": p for p in cleaned_writer.parts},
            "rejected_rows.csv": rejected_path if invalid else None,
            "validation_report.json": report_path,
        },
    )
    summary["outputs"]["bundle_size_bytes"] = bundle_path.stat().st_size
    return summary


def _write_report(path: Path, summary: dict) -> None:
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(summary, fh, indent=2, ensure_ascii=False)


def _empty_summary(template: DatasetTemplate, default_country: str, chunk_size: int) -> dict:
    return {
        "status": "completed",
        "error": None,
        "dataset_type": template.key,
        "default_country": default_country,
        "chunk_size": chunk_size,
        "totals": {"total_rows": 0, "valid_rows": 0, "invalid_rows": 0,
                   "rows_with_warnings": 0, "quality_score": 0.0},
        "chunks": {"count": 0, "rows_per_chunk": chunk_size, "files": []},
        "issues_by_severity": {},
        "issues_by_rule": {},
        "issues_by_column": {},
        "header": {},
        "sample_issues": [],
        "outputs": {},
        "processing_seconds": 0.0,
    }
