"""Create the app tables and the login secret if they are missing.

Run:  python -m copilot.migrate
Safe to repeat: it never deletes or replaces anything.
"""
import secrets
from pathlib import Path

from copilot.config import ROOT, SQL_DIR, connect
from copilot.load import run_sql_file


def migrate(connection) -> None:
    run_sql_file(connection.cursor(), SQL_DIR / "05_app_tables.sql")
    connection.commit()


def add_secret(env_file: Path) -> bool:
    """Add a random APP_SECRET to .env, but only when there is none. It is never printed."""
    text = env_file.read_text(encoding="utf-8") if env_file.exists() else ""
    if any(line.startswith("APP_SECRET=") for line in text.splitlines()):
        return False
    gap = "" if not text or text.endswith("\n") else "\n"
    with env_file.open("a", encoding="utf-8") as file:
        file.write(f"{gap}APP_SECRET={secrets.token_hex(32)}\n")
    return True


def main() -> None:
    connection = connect()
    migrate(connection)
    connection.close()
    print("App tables are ready.")
    if add_secret(ROOT / ".env"):
        print("A new random APP_SECRET was added to .env.")


if __name__ == "__main__":
    main()
