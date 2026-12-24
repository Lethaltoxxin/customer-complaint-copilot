"""Create the app tables if they are missing. Safe to repeat: it never deletes anything.

Run:  python -m copilot.migrate
"""
from copilot.config import SQL_DIR, connect
from copilot.load import run_sql_file


def migrate(connection) -> None:
    run_sql_file(connection.cursor(), SQL_DIR / "05_app_tables.sql")
    connection.commit()


def main() -> None:
    connection = connect()
    migrate(connection)
    connection.close()
    print("App tables are ready.")


if __name__ == "__main__":
    main()
