"""Tests for the health summary, with made-up calls in the separate test database."""
import json
import os

import pytest

from copilot.config import connect
from copilot.migrate import migrate
from copilot.monitor import summary

TEST_DATABASE = os.getenv("MYSQL_TEST_DATABASE", "complaint_copilot_test")


@pytest.fixture
def empty():
    connection = connect(TEST_DATABASE)
    migrate(connection)
    cursor = connection.cursor()
    for table in ("ai_call", "app_error", "pipeline_run", "quality_result"):
        cursor.execute(f"DELETE FROM {table}")
    yield connection
    connection.rollback()  # nothing from these tests is kept
    connection.close()


def add_call(connection, provider="baseline", latency=10, ok=1, cost=0, when="NOW()", error=None):
    connection.cursor().execute(
        f"""INSERT INTO ai_call (called_at, purpose, provider, model, input_tokens, output_tokens, cost_inr,
                                 latency_ms, ok, error_text)
            VALUES ({when}, 'label', %s, 'made-up', 100, 20, %s, %s, %s, %s)""",
        (provider, cost, latency, ok, error))


def test_empty_database_gives_zeros_not_errors(empty):
    numbers = summary(empty)
    assert numbers["ai_total"] == {"calls": 0, "errors": 0, "input_tokens": 0, "output_tokens": 0, "cost_inr": 0}
    assert numbers["ai_p95_latency_ms"] is None
    assert numbers["last_runs"] == numbers["failed_checks"] == numbers["recent_errors"] == []


def test_totals_split_by_day_and_provider(empty):
    add_call(empty, "claude", cost="1.25")
    add_call(empty, "claude", cost="0.50", when="NOW() - INTERVAL 2 DAY")
    add_call(empty, "baseline", ok=0, error="it broke")
    numbers = summary(empty)
    assert numbers["ai_total"] == {"calls": 3, "errors": 1, "input_tokens": 300, "output_tokens": 60, "cost_inr": 1.75}
    assert (numbers["ai_today"]["calls"], numbers["ai_today"]["cost_inr"]) == (2, 1.25)
    assert [(row["provider"], row["calls"], row["cost_inr"]) for row in numbers["ai_by_provider"]] == [
        ("baseline", 1, 0), ("claude", 2, 1.75)]
    assert numbers["recent_errors"][0]["detail"] == "it broke"


@pytest.mark.parametrize("calls, expected", [(1, 1), (20, 19), (100, 95)])
def test_p95_latency(empty, calls, expected):
    for latency in range(1, calls + 1):
        add_call(empty, latency=latency)
    assert summary(empty)["ai_p95_latency_ms"] == expected


def test_runs_and_failed_checks_are_listed_and_json_ready(empty):
    cursor = empty.cursor()
    cursor.execute("INSERT INTO pipeline_run (run_date, status, error_text) VALUES ('2026-06-15', 'failed', 'why')")
    run_id = cursor.lastrowid
    cursor.executemany("INSERT INTO quality_result (run_id, check_name, severity, passed, detail) "
                       "VALUES (%s, %s, 'stop', %s, 'd')", [(run_id, "good", 1), (run_id, "bad", 0)])
    cursor.execute("INSERT INTO app_error (place, error_type, detail) VALUES ('api', 'ValueError', 'oops')")
    numbers = summary(empty)
    assert (numbers["last_runs"][0]["run_date"], numbers["last_runs"][0]["error_text"]) == ("2026-06-15", "why")
    assert [check["check_name"] for check in numbers["failed_checks"]] == ["bad"]
    assert numbers["recent_errors"][0]["place"] == "api"
    json.dumps(numbers)
