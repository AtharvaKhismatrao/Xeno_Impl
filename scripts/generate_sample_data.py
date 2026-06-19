"""Generate sample CSV datasets for Sentinel.

Writes the curated "dirty" demo files (small, every rule exercised) plus an
optional large customers file to demonstrate chunking / scale.

Usage:
    python scripts/generate_sample_data.py                 # small samples only
    python scripts/generate_sample_data.py --large 250000  # + big customers file
"""
from __future__ import annotations

import argparse
import csv
import random
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "sample_data"
sys.path.insert(0, str(ROOT / "backend"))

from app.sample_data import SAMPLES  # noqa: E402

FIRST = ["Aarav", "Shanaya", "Vihaan", "Ananya", "Kabir", "Ira", "Reyansh", "Myra",
         "Arjun", "Diya", "Vivaan", "Aanya", "Krish", "Sara", "Dev", "Kiara"]
LAST = ["Madan", "Talwar", "Shenoy", "Jha", "Sarna", "Chatterjee", "Shetty", "Rau",
        "Gill", "Agrawal", "Varghese", "Vyas", "Reddy", "Nair", "Bose", "Kapoor"]
CITIES = ["Chennai", "Pune", "Kolkata", "Delhi", "Mumbai", "Hyderabad", "Bangalore", "Ahmedabad"]
DOMAINS = ["gmail.com", "yahoo.com", "hotmail.com", "outlook.com"]


def write_curated() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for key, text in SAMPLES.items():
        path = OUT_DIR / f"{key}_sample_dirty.csv"
        path.write_text(text, encoding="utf-8")
        print(f"  wrote {path.relative_to(ROOT)}  ({len(text.splitlines()) - 1} rows)")


def write_large_customers(n: int) -> None:
    path = OUT_DIR / f"customers_large_{n}.csv"
    start = date(2023, 1, 1)
    rng = random.Random(42)
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["customer_id", "full_name", "email", "phone_number", "city", "signup_date"])
        used_ids: set[int] = set()
        for i in range(n):
            cid = rng.randint(100000, 999999)
            name = f"{rng.choice(FIRST)} {rng.choice(LAST)}"
            email = f"{name.split()[0].lower()}{rng.randint(1, 99)}@{rng.choice(DOMAINS)}"
            phone = f"{rng.choice('6789')}{rng.randint(0, 999999999):09d}"
            city = rng.choice(CITIES)
            signup = (start + timedelta(days=rng.randint(0, 870))).isoformat()

            # Inject ~8% deliberate errors to make validation visible.
            roll = rng.random()
            if roll < 0.02:
                phone = phone[:5]                     # too short
            elif roll < 0.035:
                email = "broken-email"                # bad email
            elif roll < 0.05:
                signup = "2099-01-01"                 # future date
            elif roll < 0.065:
                email = ""                            # missing (optional)
            elif roll < 0.08 and used_ids:
                cid = rng.choice(list(used_ids))      # duplicate id

            used_ids.add(cid)
            w.writerow([cid, name, email, phone, city, signup])
    size_mb = path.stat().st_size / 1048576
    print(f"  wrote {path.relative_to(ROOT)}  ({n:,} rows, {size_mb:.1f} MB)")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--large", type=int, default=0, help="rows for a large customers file")
    args = ap.parse_args()

    print("Generating curated sample datasets:")
    write_curated()
    if args.large:
        print("Generating large file:")
        write_large_customers(args.large)
    print("Done.")


if __name__ == "__main__":
    main()
