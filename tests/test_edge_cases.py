"""Tricky made-up complaints, loaded into a separate test database (never the real one)."""
import os

import pytest

from copilot.config import connect
from copilot.load import build

TEST_DATABASE = os.getenv("MYSQL_TEST_DATABASE", "complaint_copilot_test")


def complaint(number, **changes):
    values = {
        "id": str(number), "received": "2026-05-30", "product": "Mortgage", "sub_product": "FHA mortgage",
        "issue": "Trouble", "sub_issue": "", "text": "Same words", "public": "", "company": "Test Bank",
        "state": "TX", "zip": "770XX", "tags": "", "via": "Web", "sent": "2026-05-30",
        "response": "Closed with explanation", "timely": "Yes",
    }
    return tuple({**values, **changes}.values())


@pytest.fixture(scope="module")
def tiny():
    connection = connect(TEST_DATABASE)
    build(connection, [
        complaint(1, state="", sub_product="", tags="Older American, Servicemember"),
        complaint(2, company="TEST BANK", text="'; DROP TABLE fact_complaint; -- 100% 😀"),
        complaint(3, sent="2026-06-02", timely="No", response="Closed with monetary relief"),
    ])
    yield connection
    connection.close()


def one(connection, sql):
    cursor = connection.cursor()
    cursor.execute(sql)
    return cursor.fetchall()


def test_blank_values_are_kept_not_lost(tiny):
    assert one(tiny, "SELECT COUNT(*) FROM fact_complaint") == [(3,)]
    assert one(tiny, """SELECT s.state, p.sub_product FROM fact_complaint f JOIN dim_state s USING (state_key)
                        JOIN dim_product p USING (product_key) WHERE complaint_id = 1""") == [("Not given", "Not given")]


def test_two_tags_set_both_flags(tiny):
    assert one(tiny, "SELECT is_servicemember, is_older_american FROM fact_complaint WHERE complaint_id = 1") == [(1, 1)]


def test_dangerous_looking_text_is_stored_as_plain_text(tiny):
    assert one(tiny, "SELECT narrative FROM complaint_text WHERE complaint_id = 2") == [
        ("'; DROP TABLE fact_complaint; -- 100% 😀",)]


def test_company_name_in_capitals_is_the_same_company(tiny):
    assert one(tiny, "SELECT COUNT(*) FROM dim_company") == [(1,)]


def test_calendar_crosses_the_month_end(tiny):
    assert one(tiny, "SELECT COUNT(*) FROM dim_date") == [(4,)]  # 30 May, 31 May, 1 June, 2 June
    assert one(tiny, "SELECT days_to_send FROM fact_complaint WHERE complaint_id = 3") == [(3,)]


def test_loading_twice_does_not_make_doubles(tiny):
    build(tiny, [complaint(1), complaint(2)])
    assert one(tiny, "SELECT COUNT(*) FROM fact_complaint") == [(2,)]
