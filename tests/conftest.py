"""Things that several tests share. Needs the downloaded data and a filled database."""
from collections import namedtuple

import pytest

from copilot.config import connect
from copilot.load import read_sample

Row = namedtuple("Row", "id received product sub_product issue sub_issue text public_response company "
                        "state zip tags via sent response timely")


@pytest.fixture(scope="session")
def raw_rows():
    """The 20,000 rows picked straight from the original files, not from the database."""
    return read_sample()


@pytest.fixture(scope="session")
def sample(raw_rows):
    return [Row(*row) for row in raw_rows]


@pytest.fixture(scope="session")
def db():
    connection = connect()
    yield connection
    connection.close()


@pytest.fixture(scope="session")
def fetch(db):
    def run(sql, params=()):
        cursor = db.cursor()
        cursor.execute(sql, params)
        return cursor.fetchall()
    return run
