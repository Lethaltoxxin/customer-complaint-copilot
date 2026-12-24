"""Settings shared by every script. Secrets are read from the .env file."""
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
SQL_DIR = ROOT / "sql"
RESULTS_DIR = ROOT / "results"

SAMPLE_SIZE = 20_000
RANDOM_SEED = 42  # same seed = same "random" sample every time


def connect(database: str | None = None):
    """Open a MySQL connection using the project's own limited login."""
    import mysql.connector

    load_dotenv(ROOT / ".env")
    missing = [k for k in ("MYSQL_USER", "MYSQL_PASSWORD", "MYSQL_DATABASE") if not os.getenv(k)]
    if missing:
        raise SystemExit(f"Missing in .env: {', '.join(missing)}. Run: python -m copilot.setup_db")
    return mysql.connector.connect(
        host=os.getenv("MYSQL_HOST", "127.0.0.1"),
        port=int(os.getenv("MYSQL_PORT", "3306")),
        user=os.environ["MYSQL_USER"],
        password=os.environ["MYSQL_PASSWORD"],
        database=database or os.environ["MYSQL_DATABASE"],
        charset="utf8mb4",
    )
