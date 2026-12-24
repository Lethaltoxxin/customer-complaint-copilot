"""Split the big archive files into one small file per day, so each daily run is quick.

Important: these are REPLAYED complaints. The CFPB stopped publishing complaint text in
August 2026, so nothing new arrives. We act out "new arrivals" by taking the archive
complaints that the first load did not use, one received-date at a time.
"""
import hashlib
import json
import shutil
import uuid
from collections import defaultdict
from datetime import date
from pathlib import Path

from copilot.config import RAW_DIR, ROOT
from copilot.download import FILES
from copilot.load import COLUMNS, read_rows_with_text

INTERIM_DIR = ROOT / "data" / "interim"
NO_DATE = "no_date"  # complaints whose received date cannot be read are kept here, not lost
RECEIVED = COLUMNS.index("Date received")


def read_date(text: str) -> date | None:
    """Turn '2026-06-15' into a date. Anything else gives None."""
    try:
        parsed = date.fromisoformat(text)
    except ValueError:
        return None
    return parsed if parsed.isoformat() == text else None


def prepare_archive(raw_dir: Path = RAW_DIR, interim_dir: Path = INTERIM_DIR, names=FILES) -> Path:
    """Return the folder of day files. It is only rebuilt when the archive files change."""
    paths = [raw_dir / name for name in names]
    missing = [path.name for path in paths if not path.exists()]
    if missing:
        raise FileNotFoundError(f"Missing in {raw_dir}: {missing}. Run: python -m copilot.download")

    facts = [(path.name, path.stat().st_size, int(path.stat().st_mtime)) for path in paths]
    folder = interim_dir / f"days-{hashlib.sha256(repr(facts).encode()).hexdigest()[:12]}"
    if folder.exists():
        return folder

    days = defaultdict(list)
    for path in paths:
        for row in read_rows_with_text(path):
            day = read_date(row[RECEIVED])
            days[day.isoformat() if day else NO_DATE].append(row)

    # Build under another name first, so a half-finished folder is never used.
    building = interim_dir / f"building-{uuid.uuid4().hex}"
    building.mkdir(parents=True)
    for day, rows in days.items():
        (building / f"{day}.json").write_text(json.dumps(rows), encoding="utf-8")
    counts = {day: len(rows) for day, rows in sorted(days.items())}
    (building / "counts.json").write_text(json.dumps(counts, indent=1), encoding="utf-8")
    try:
        building.rename(folder)
    except OSError:
        shutil.rmtree(building, ignore_errors=True)
        if not folder.exists():  # a real problem, not just another run finishing first
            raise
    return folder


def read_counts(folder: Path) -> dict[str, int]:
    """How many complaints the archive has for each received date."""
    return json.loads((folder / "counts.json").read_text(encoding="utf-8"))


def read_day(folder: Path, day: date) -> list[tuple]:
    """All archive complaints received on one day. A day with none gives an empty list."""
    path = folder / f"{day.isoformat()}.json"
    if not path.exists():
        return []
    return [tuple(row) for row in json.loads(path.read_text(encoding="utf-8"))]
