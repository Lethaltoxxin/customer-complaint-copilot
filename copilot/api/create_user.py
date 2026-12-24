"""Add a person who may use the app. The password is typed in, never put in a file or a command.

Run:  python -m copilot.api.create_user priya --role agent
"""
import argparse
import getpass
import re

from mysql.connector import IntegrityError

from copilot.api.database import audit, change
from copilot.api.security import MIN_PASSWORD, hash_password
from copilot.config import connect


def add_user(connection, username: str, password: str, role: str) -> None:
    if not re.fullmatch(r"[a-z0-9_.-]{3,50}", username):
        raise ValueError("The username needs 3 to 50 small letters, digits, dots, dashes or underscores.")
    if role not in ("agent", "manager"):
        raise ValueError("The role must be agent or manager.")
    if not MIN_PASSWORD <= len(password) <= 200:
        raise ValueError(f"The password needs {MIN_PASSWORD} to 200 characters.")
    if username in password.lower():
        raise ValueError("The password must not contain the username.")
    try:
        change(connection, "INSERT INTO app_user (username, password_hash, role) VALUES (%s, %s, %s)",
               (username, hash_password(password), role))
    except IntegrityError:
        raise ValueError(f"The username {username} is already taken.") from None
    audit(connection, username, "user_created", detail=role)
    connection.commit()


def main() -> None:
    parser = argparse.ArgumentParser(description="Add a person who may use the app.")
    parser.add_argument("username")
    parser.add_argument("--role", choices=["agent", "manager"], default="agent")
    choice = parser.parse_args()
    password = getpass.getpass(f"Password (at least {MIN_PASSWORD} characters): ")
    if password != getpass.getpass("The same password again: "):
        raise SystemExit("The two passwords are not the same. Nothing was saved.")
    connection = connect()
    try:
        add_user(connection, choice.username, password, choice.role)
    except ValueError as error:
        raise SystemExit(str(error))
    finally:
        connection.close()
    print(f"{choice.username} can now log in as {choice.role}.")


if __name__ == "__main__":
    main()
