"""Things that several tests share. Needs the downloaded data.

Tests never touch the real database. They build their own copy of the 20,000
complaints in the test database, so new daily complaints cannot confuse them.
"""
import os
from collections import namedtuple

import pytest

from copilot.config import connect
from copilot.load import build, read_sample

Row = namedtuple("Row", "id received product sub_product issue sub_issue text public_response company "
                        "state zip tags via sent response timely")


TEST_DATABASE = os.getenv("MYSQL_TEST_DATABASE", "complaint_copilot_test")
USE_FULL_DATA = ("test_load", "test_questions", "test_report_views", "test_powerbi")


def pytest_collection_modifyitems(items):
    """Run the tests that need all 20,000 rows first. The others then replace the test data."""
    items.sort(key=lambda item: item.path.stem not in USE_FULL_DATA)


@pytest.fixture(scope="session")
def raw_rows():
    """The 20,000 rows picked straight from the original files, not from the database."""
    return read_sample()


@pytest.fixture(scope="session")
def sample(raw_rows):
    return [Row(*row) for row in raw_rows]


@pytest.fixture(scope="session")
def db(raw_rows):
    connection = connect(TEST_DATABASE)
    build(connection, raw_rows)
    connection.autocommit = True  # otherwise this connection keeps the tables locked for later tests
    yield connection
    connection.close()


@pytest.fixture(scope="session")
def fetch(db):
    def run(sql, params=()):
        cursor = db.cursor()
        cursor.execute(sql, params)
        return cursor.fetchall()
    return run
