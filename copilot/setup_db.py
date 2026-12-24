"""One-time setup: make the project's databases and its own limited login.

Run:  python -m copilot.setup_db
You type your MySQL admin password here. It is used once and is never saved.
The project's own new password is random and is saved only in .env.
"""
import getpass
import secrets

import mysql.connector

from copilot.config import ROOT, connect

HOST, PORT = "127.0.0.1", 3306
DATABASE, TEST_DATABASE = "complaint_copilot", "complaint_copilot_test"
APP_USER = "copilot_app"
LOGIN_HOSTS = ("localhost", "127.0.0.1")


def ask_admin_connection():
    name = input("MySQL admin user name (press Enter for root): ").strip() or "root"
    for attempts_left in (2, 1, 0):
        password = getpass.getpass(f"Password for {name} (nothing shows while you type): ")
        try:
            return mysql.connector.connect(host=HOST, port=PORT, user=name, password=password)
        except mysql.connector.Error as error:
            print(f"Could not sign in: {error.msg}. Tries left: {attempts_left}")
    raise SystemExit("Stopped. Nothing was changed.")


def main() -> None:
    env_file = ROOT / ".env"
    if env_file.exists():
        raise SystemExit(".env already exists, so setup was already done. Nothing was changed.")

    admin = ask_admin_connection()
    cursor = admin.cursor()

    # Never touch something that was here before this project.
    cursor.execute("SELECT COUNT(*) FROM mysql.user WHERE user = %s", (APP_USER,))
    users = cursor.fetchone()[0]
    cursor.execute(
        "SELECT COUNT(*) FROM information_schema.schemata WHERE schema_name IN (%s, %s)",
        (DATABASE, TEST_DATABASE),
    )
    databases = cursor.fetchone()[0]
    if users or databases:
        raise SystemExit(
            f"Found an existing '{APP_USER}' login or '{DATABASE}' database. "
            "Stopped so nothing of yours is overwritten."
        )

    app_password = secrets.token_urlsafe(24)
    for name in (DATABASE, TEST_DATABASE):
        cursor.execute(f"CREATE DATABASE {name} CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci")
    for host in LOGIN_HOSTS:
        cursor.execute(f"CREATE USER '{APP_USER}'@'{host}' IDENTIFIED BY %s", (app_password,))
        for name in (DATABASE, TEST_DATABASE):
            cursor.execute(f"GRANT ALL PRIVILEGES ON {name}.* TO '{APP_USER}'@'{host}'")
    admin.close()

    env_file.write_text(
        f"MYSQL_HOST={HOST}\nMYSQL_PORT={PORT}\nMYSQL_DATABASE={DATABASE}\n"
        f"MYSQL_USER={APP_USER}\nMYSQL_PASSWORD={app_password}\n",
        encoding="utf-8",
    )
    connect().close()  # prove the new login works
    print("\nSUCCESS: databases and project login are ready. You can go back to the chat.")


if __name__ == "__main__":
    main()
