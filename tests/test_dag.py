"""Tests for the Airflow schedule. Airflow does not run on Windows, so there these are skipped.
On GitHub Actions they run with real Airflow, and then the schedule itself is run for one day."""
import importlib.util
import inspect
import sys
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from copilot.config import ROOT

pytest.importorskip("airflow.sdk", reason="Airflow is not installed here (it needs Linux); CI runs these tests")


@pytest.fixture(scope="module")
def module():
    spec = importlib.util.spec_from_file_location("complaints_daily", ROOT / "dags" / "complaints_daily.py")
    loaded = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = loaded
    spec.loader.exec_module(loaded)
    return loaded


@pytest.fixture(scope="module")
def dag(module):
    return module.complaints_daily()


def test_steps_run_in_the_right_order(dag):
    after = {task.task_id: task.downstream_task_ids for task in dag.tasks}
    assert after == {
        "choose_day": {"check_and_load", "find_spikes"},
        "prepare_archive": {"check_and_load"},
        "check_and_load": {"label", "find_spikes"},
        "label": {"find_spikes"},
        "find_spikes": set(),
    }


def test_schedule_plays_missed_days_one_at_a_time(dag):
    assert dag.catchup and dag.max_active_runs == 1
    assert all(task.retries == 2 and task.depends_on_past for task in dag.tasks)
    assert (dag.end_date - dag.start_date).days == 89  # 90 archive days


def test_real_days_map_to_archive_days(module):
    assert module.to_archive_day(date(2026, 12, 26)) == date(2026, 5, 1)
    assert module.to_archive_day(date(2027, 1, 1)) == date(2026, 5, 7)
    assert module.to_archive_day(module.LAST_REAL_DAY) == date(2026, 7, 29)


@pytest.mark.parametrize("real_day", [date(2026, 12, 25), date(2027, 3, 26)])
def test_days_outside_the_replay_are_refused(module, real_day):
    with pytest.raises(ValueError, match="replay_date"):
        module.to_archive_day(real_day)


@pytest.mark.parametrize("context, expected", [
    ({"params": {"replay_date": None}, "logical_date": datetime(2026, 12, 27, tzinfo=timezone.utc)}, "2026-05-02"),
    ({"params": {"replay_date": "2026-06-15"}, "logical_date": datetime(2030, 1, 1, tzinfo=timezone.utc)}, "2026-06-15"),
    # A run started by hand can have no logical date. Then the time it was asked to run is used.
    ({"params": {}, "logical_date": None,
      "dag_run": SimpleNamespace(run_after=datetime(2026, 12, 28, 9, tzinfo=timezone.utc))}, "2026-05-03"),
])
def test_choose_day(module, dag, monkeypatch, context, expected):
    monkeypatch.setattr(module, "get_current_context", lambda: context)
    assert dag.get_task("choose_day").python_callable() == expected


def test_an_ai_warning_turns_the_airflow_step_red(dag, monkeypatch):
    from copilot.pipeline import daily

    monkeypatch.setattr("copilot.config.connect", lambda: SimpleNamespace(close=lambda: None))
    monkeypatch.setattr(daily, "label_complaints", lambda connection, run_id: (0, "ai_labels: no model"))
    with pytest.raises(RuntimeError, match="no model"):
        dag.get_task("label").python_callable(1)


def test_retries_wait_a_little(dag):
    assert dag.get_task("check_and_load").retry_delay >= timedelta(minutes=1)


def test_no_step_input_uses_a_name_that_airflow_keeps_for_itself(dag):
    """Airflow refuses such a step, but only when it really runs: 'label(run_id)' once failed like this."""
    from airflow.sdk import Context

    reserved = set(Context.__annotations__)
    assert "run_id" in reserved
    for task in dag.tasks:
        assert not reserved & set(inspect.signature(task.python_callable).parameters), task.task_id
