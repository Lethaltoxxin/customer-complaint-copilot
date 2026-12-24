"""Airflow runs the daily pipeline from here.

These are REPLAYED days, not live data. The CFPB stopped publishing complaint text in
August 2026, so each real calendar day plays one day from the archive, in order:

    real day 26 Dec 2026  ->  archive day  1 May 2026
    real day 27 Dec 2026  ->  archive day  2 May 2026
    ...
    real day 25 Mar 2027  ->  archive day 29 Jul 2026  (the last one; then the schedule ends)

To replay one chosen day, press "Trigger" and fill in replay_date.
"""
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from airflow.sdk import Param, dag, get_current_context, task

sys.path.append(str(Path(__file__).resolve().parent.parent))  # so tasks can import copilot

FIRST_REAL_DAY = date(2026, 12, 26)
FIRST_ARCHIVE_DAY = date(2026, 5, 1)
LAST_ARCHIVE_DAY = date(2026, 7, 29)
LAST_REAL_DAY = FIRST_REAL_DAY + (LAST_ARCHIVE_DAY - FIRST_ARCHIVE_DAY)


def to_archive_day(real_day: date) -> date:
    """Which archive day is played on this real day?"""
    if not FIRST_REAL_DAY <= real_day <= LAST_REAL_DAY:
        raise ValueError(f"The replay runs from {FIRST_REAL_DAY} to {LAST_REAL_DAY}, not on {real_day}. "
                         "Trigger with replay_date to choose an archive day yourself.")
    return FIRST_ARCHIVE_DAY + (real_day - FIRST_REAL_DAY)


def midnight(day: date) -> datetime:
    return datetime(day.year, day.month, day.day, tzinfo=timezone.utc)


@dag(
    schedule="@daily",
    start_date=midnight(FIRST_REAL_DAY),
    end_date=midnight(LAST_REAL_DAY),
    catchup=True,        # days missed while Airflow was off are still played, in order (90 runs at most)
    max_active_runs=1,   # one day at a time, because spike checks look at the days before
    default_args={
        "retries": 2,    # safe, because repeating a day adds nothing twice
        "retry_delay": timedelta(minutes=2),
        "execution_timeout": timedelta(minutes=30),
        "depends_on_past": True,  # do not jump over a failed day
    },
    params={"replay_date": Param(None, type=["null", "string"], format="date",
                                 description="Archive day to replay, like 2026-05-01. Empty = follow the calendar.")},
    tags=["complaints"],
    doc_md=__doc__,
)
def complaints_daily():
    @task
    def choose_day() -> str:
        """Turn today's real date into an archive day."""
        context = get_current_context()
        chosen = context["params"].get("replay_date")
        if chosen:
            return date.fromisoformat(chosen).isoformat()
        real_time = context.get("logical_date") or context["dag_run"].run_after
        return to_archive_day(real_time.date()).isoformat()

    @task
    def prepare_archive() -> str:
        """Split the archive into day files (only the first run does real work)."""
        from copilot.pipeline import archive

        return str(archive.prepare_archive())

    @task
    def check_and_load(day: str, days_dir: str) -> int:
        """Quality checks and loading are one task because they share one transaction: all or nothing."""
        from copilot.config import connect
        from copilot.pipeline.daily import load_day

        connection = connect()
        try:
            result = load_day(connection, date.fromisoformat(day), Path(days_dir))
        finally:
            connection.close()
        print(result)
        return result["run_id"]

    @task
    def label(load_id: int) -> int:
        """Give new complaints a topic and urgency with the free model."""
        from copilot.pipeline.daily import label_complaints

        return run_step(label_complaints, load_id)

    @task
    def find_spikes(load_id: int, day: str) -> int:
        """Look for topics with far more complaints than usual."""
        from copilot.pipeline.daily import look_for_spikes

        return run_step(look_for_spikes, load_id, date.fromisoformat(day))

    def run_step(step, *arguments) -> int:
        from copilot.config import connect

        connection = connect()
        try:
            count, warning = step(connection, *arguments)
        finally:
            connection.close()
        if warning:  # show it red in Airflow and let the retry try again
            raise RuntimeError(warning)
        return count

    day = choose_day()
    load_id = check_and_load(day, prepare_archive())
    label(load_id) >> find_spikes(load_id, day)


complaints_daily()
