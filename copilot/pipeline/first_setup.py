"""Prepare the Docker database: download, load, add the app tables, and label.

Docker runs this each time the stack starts. The big load happens only when the star is
empty, because loading again would remove the days that the pipeline has added since.
"""
import mysql.connector

from copilot import download, load, migrate
from copilot.config import connect
from copilot.pipeline.daily import get_one


def star_is_filled(connection) -> bool:
    try:
        return get_one(connection.cursor(), "SELECT COUNT(*) FROM fact_complaint") > 0
    except mysql.connector.errors.ProgrammingError:  # the table does not exist yet
        return False


def main() -> None:
    download.main()
    connection = connect()
    if star_is_filled(connection):
        print("The star is already filled, so it is not loaded again.")
    else:
        load.main()
    migrate.migrate(connection)
    try:
        from copilot.ai.label import label_new
        print(f"labels added: {label_new(connection):,}")
    except (Exception, SystemExit) as error:
        print(f"WARNING: no labels were added. {type(error).__name__}: {error}")
    connection.close()
    print("Setup is finished.")


if __name__ == "__main__":
    main()
