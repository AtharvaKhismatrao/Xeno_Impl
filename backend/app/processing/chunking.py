"""Output chunking utilities.

``ChunkedCsvWriter`` writes cleaned rows into rolling part files of at most
``chunk_size`` rows each. Files are created lazily so an exact multiple of
``chunk_size`` never leaves a trailing empty part. This keeps the whole pipeline
streaming and memory-bounded regardless of input size.
"""
from __future__ import annotations

import csv
import zipfile
from pathlib import Path


class ChunkedCsvWriter:
    def __init__(self, out_dir: Path, prefix: str, fieldnames: list[str], chunk_size: int):
        self.out_dir = Path(out_dir)
        self.out_dir.mkdir(parents=True, exist_ok=True)
        self.prefix = prefix
        self.fieldnames = fieldnames
        self.chunk_size = max(1, int(chunk_size))
        self.parts: list[Path] = []
        self.total_rows = 0
        self._part_index = 0
        self._rows_in_part = self.chunk_size  # force a new file on first write
        self._fh = None
        self._writer: csv.DictWriter | None = None

    def write(self, row: dict) -> None:
        if self._rows_in_part >= self.chunk_size:
            self._rotate()
        self._writer.writerow(row)  # type: ignore[union-attr]
        self._rows_in_part += 1
        self.total_rows += 1

    def _rotate(self) -> None:
        self.close()
        self._part_index += 1
        path = self.out_dir / f"{self.prefix}_part_{self._part_index:03d}.csv"
        self._fh = open(path, "w", newline="", encoding="utf-8")
        self._writer = csv.DictWriter(
            self._fh, fieldnames=self.fieldnames, extrasaction="ignore"
        )
        self._writer.writeheader()
        self._rows_in_part = 0
        self.parts.append(path)

    def close(self) -> None:
        if self._fh is not None:
            self._fh.close()
            self._fh = None
            self._writer = None


def concatenate_parts(parts: list[Path], out_fh, encoding: str = "utf-8") -> None:
    """Stream-concatenate chunk parts into one CSV, keeping a single header."""
    for idx, part in enumerate(parts):
        with open(part, "r", encoding=encoding) as fh:
            for line_no, line in enumerate(fh):
                if line_no == 0 and idx > 0:
                    continue  # skip repeated header
                out_fh.write(line)


def build_bundle(zip_path: Path, files: dict[str, Path]) -> Path:
    """Create a zip bundle. ``files`` maps arcname -> source path."""
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for arcname, src in files.items():
            if src and Path(src).exists():
                zf.write(src, arcname)
    return zip_path
