"""T1-T2: find the POS files of a business day and decide whether enough stores have arrived."""
from __future__ import annotations

import datetime as dt
from pathlib import Path

import re
import csv

def list_sales_files(landing_dir, business_date: dt.date) -> dict[str, Path]:
    """T1. {store_id: path} of the files that count for this business day (DATASET.md §2)."""
    folder = Path(landing_dir) / "sales" / business_date.isoformat()
    result = {}
    latest = {}
    if not folder.exists():
        return result
    for item in folder.iterdir():
        match = re.fullmatch(r"([A-Z]+\d+)(_v(\d+))?\.csv", item.name, re.IGNORECASE)
        if match is None:
            continue
        if item.stat().st_size == 0:
            continue
        store = match.group(1).upper()
        version = 1
        if match.group(3) is not None:
            version = int(match.group(3))

        if store not in latest or version > latest[store]:
            latest[store] = version
            result[store] = item
    return result

def expected_stores(landing_dir, business_date: dt.date) -> list[str]:
    """T2. Sorted ids of the stores that are open on this business day (landing/stores.csv)."""
    result = []
    with open(Path(landing_dir) / "stores.csv", newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            opened = dt.date.fromisoformat(row['opened_on'])
            if business_date < opened:
                continue
            if row['closed_on'] != "":
                closed = dt.date.fromisoformat(row["closed_on"])
                if business_date >= closed:
                    continue
            result.append(row['store_id'])
    return sorted(result)

def sales_ready(landing_dir, business_date: dt.date, min_share: float) -> bool:
    """T2. True when files from at least `min_share` of the expected stores have arrived."""
    expected = expected_stores(landing_dir, business_date)
    files = list_sales_files(landing_dir, business_date)
    if len(expected) == 0:
        return True
    arrived = 0
    for store in expected:
        if store in files:
            arrived += 1
    return (arrived / len(expected)) >= min_share 
