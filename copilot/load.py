"""Read the archive, pick 20,000 complaints with text, and fill the database.

Run:  python -m copilot.load
It rebuilds the tables from scratch each time, so running it twice is safe.
"""
import csv
import io
import random
import zipfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from copilot.config import RANDOM_SEED, RAW_DIR, SAMPLE_SIZE, SQL_DIR, connect
from copilot.download import FILES

# The column names in the file, in the same order as the staging table.
COLUMNS = [
    "Complaint ID", "Date received", "Product", "Sub-product", "Issue", "Sub-issue",
    "Consumer complaint narrative", "Company public response", "Company", "State", "ZIP code",
    "Tags", "Submitted via", "Date sent to company", "Company response to consumer",
    "Timely response?",
]
TEXT_COLUMN = COLUMNS.index("Consumer complaint narrative")
BATCH = 1_000


def read_rows_with_text(path: Path) -> list[tuple]:
    """Return only the complaints in one zip file that have text."""
    csv.field_size_limit(10_000_000)  # some complaints are very long
    with zipfile.ZipFile(path) as archive:
        with archive.open(archive.namelist()[0]) as raw:
            reader = csv.DictReader(io.TextIOWrapper(raw, "utf-8-sig", newline=""))
            missing = set(COLUMNS) - set(reader.fieldnames or [])
            if missing:
                raise ValueError(f"{path.name}: the file layout changed, missing {missing}")
            return [
                tuple(row[name].strip() for name in COLUMNS)
                for row in reader
                if row["Consumer complaint narrative"].strip()
            ]


def pick_sample(rows: list[tuple], size: int, seed: int) -> list[tuple]:
    """Pick rows at random, but always the same ones for the same seed."""
    if len(rows) < size:
        raise ValueError(f"Need {size} complaints with text but found only {len(rows)}")
    ordered = sorted(rows, key=lambda row: int(row[0]))
    return sorted(random.Random(seed).sample(ordered, size), key=lambda row: int(row[0]))


def read_sample() -> list[tuple]:
    with ProcessPoolExecutor(max_workers=len(FILES)) as pool:
        parts = pool.map(read_rows_with_text, [RAW_DIR / name for name in FILES])
        rows = [row for part in parts for row in part]
    print(f"complaints with text found: {len(rows):,}")
    return pick_sample(rows, SAMPLE_SIZE, RANDOM_SEED)


def run_sql_file(cursor, path: Path) -> None:
    lines = [line.split("--")[0] for line in path.read_text(encoding="utf-8").splitlines()]
    for statement in "\n".join(lines).split(";"):
        if statement.strip():
            cursor.execute(statement)


def build(connection, rows: list[tuple]) -> None:
    """Create all tables and fill them from the given rows."""
    cursor = connection.cursor()
    run_sql_file(cursor, SQL_DIR / "01_staging.sql")
    marks = ", ".join(["%s"] * len(COLUMNS))
    for start in range(0, len(rows), BATCH):
        cursor.executemany(f"INSERT INTO stg_complaint VALUES ({marks})", rows[start:start + BATCH])
    run_sql_file(cursor, SQL_DIR / "02_star_schema.sql")
    run_sql_file(cursor, SQL_DIR / "03_load_star.sql")
    run_sql_file(cursor, SQL_DIR / "05_app_tables.sql")  # only adds missing tables, never deletes
    run_sql_file(cursor, SQL_DIR / "04_report_views.sql")
    connection.commit()


def main() -> None:
    rows = read_sample()
    connection = connect()
    build(connection, rows)
    cursor = connection.cursor()
    for table in ("stg_complaint", "fact_complaint", "complaint_text", "dim_date", "dim_company",
                  "dim_product", "dim_issue", "dim_state", "dim_response"):
        cursor.execute(f"SELECT COUNT(*) FROM {table}")
        print(f"{table:<16}{cursor.fetchone()[0]:>8,}")
    connection.close()


if __name__ == "__main__":
    main()
