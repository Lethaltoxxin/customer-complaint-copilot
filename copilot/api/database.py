"""Small helpers for talking to MySQL from the API. Values always go in as %s, never glued into the SQL."""
from decimal import Decimal

from copilot.config import connect

DATABASE = None  # None = the database named in .env. The tests point this at the test database.


def open_db():
    try:
        return connect(DATABASE)
    except SystemExit as error:  # config.connect stops scripts this way; a server must keep running
        raise RuntimeError(str(error)) from None


def get_db():
    """One connection per request. Closing it undoes anything that was not committed."""
    connection = open_db()
    try:
        yield connection
    finally:
        connection.close()


def rows(connection, sql: str, params=()) -> list[dict]:
    cursor = connection.cursor(dictionary=True)
    cursor.execute(sql, params)
    return [{name: float(value) if isinstance(value, Decimal) else value for name, value in row.items()}
            for row in cursor.fetchall()]


def first(connection, sql: str, params=()) -> dict | None:
    found = rows(connection, sql, params)
    return found[0] if found else None


def change(connection, sql: str, params=()) -> int:
    """Run an INSERT or UPDATE and return how many rows it touched."""
    cursor = connection.cursor()
    cursor.execute(sql, params)
    return cursor.rowcount


def audit(connection, username: str, action: str, complaint_id=None, draft_id=None, detail: str = "") -> None:
    """Write who did what. The caller commits, so the action and its record are saved together."""
    change(connection, "INSERT INTO audit_log (username, action, complaint_id, draft_id, detail) "
                       "VALUES (%s, %s, %s, %s, %s)", (username, action, complaint_id, draft_id, detail[:500]))


def save_error(place: str, error: Exception) -> None:
    """Keep the details for us. If even this fails, print it, because there is nowhere else to put it."""
    try:
        connection = open_db()
        try:
            change(connection, "INSERT INTO app_error (place, error_type, detail) VALUES (%s, %s, %s)",
                   (place[:100], type(error).__name__[:100], str(error)[:1000]))
            connection.commit()
        finally:
            connection.close()
    except Exception as second:
        print(f"Could not save an error from {place}: {type(second).__name__}")
