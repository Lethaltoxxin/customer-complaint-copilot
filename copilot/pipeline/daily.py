"""Process one day of "new" complaints: check, load, label, and look for spikes.

Run one day:   python -m copilot.pipeline.daily --date 2026-05-01
Run a range:   python -m copilot.pipeline.daily --date 2026-05-01 --days 90

These days are REPLAYED from the CFPB archive (see archive.py): no new complaint text has
been published since August 2026. Replay in order from 2026-05-01, because the spike check
compares each day with the days before it.

Be careful with the labels of replayed days: the free topic model learned from these same
archive complaints, so its labels here look better than they would on truly new complaints.
The honest scores come from the 20,000 sample, which the model never saw (results/EVALS.md).

Safe to repeat: complaints that are already loaded are skipped.
All or nothing: each day is one transaction, so a failed day leaves no half-loaded data.
"""
import argparse
import importlib
from datetime import date, timedelta
from pathlib import Path

from copilot.config import connect
from copilot.load import BATCH, COLUMNS, run_sql_file
from copilot.pipeline.archive import NO_DATE, prepare_archive, read_counts, read_day
from copilot.pipeline.quality import Check, QualityStop, check_no_date, check_rows, check_volume

LOAD_SQL = Path(__file__).with_name("load_new.sql")
TABLES = ("stg_complaint", "fact_complaint", "complaint_text")
EARLIER_DAYS_NEEDED = 0.95  # below this, the spike check compares full days with half-empty days


def get_one(cursor, sql: str, params=()):
    cursor.execute(sql, params)
    return cursor.fetchone()[0]


def count_rows(cursor) -> dict[str, int]:
    return {table: get_one(cursor, f"SELECT COUNT(*) FROM {table}") for table in TABLES}


def longest_allowed(cursor) -> list[int | None]:
    """The longest text each staging column can hold, asked from the database itself."""
    cursor.execute("""SELECT character_maximum_length FROM information_schema.columns
                      WHERE table_schema = DATABASE() AND table_name = 'stg_complaint'
                      ORDER BY ordinal_position""")
    return [length for (length,) in cursor.fetchall()]


def skip_loaded(cursor, rows: list[tuple]) -> list[tuple]:
    """Remove the complaints that are already in the star."""
    if not rows:
        return []
    marks = ", ".join(["%s"] * len(rows))
    cursor.execute(f"SELECT complaint_id FROM fact_complaint WHERE complaint_id IN ({marks})",
                   [int(row[0]) for row in rows])
    loaded = {complaint_id for (complaint_id,) in cursor.fetchall()}
    return [row for row in rows if int(row[0]) not in loaded]


def check_earlier_days(cursor, counts: dict[str, int], run_date: date) -> Check:
    day = run_date.isoformat()
    in_archive = sum(count for name, count in counts.items() if name != NO_DATE and name < day)
    loaded = get_one(cursor, "SELECT COUNT(*) FROM fact_complaint WHERE received_date_key < %s",
                     (int(day.replace("-", "")),))
    return Check("earlier_days_loaded", "warn", loaded >= EARLIER_DAYS_NEEDED * in_archive,
                 f"{loaded} of {in_archive} earlier complaints are loaded; "
                 "if many are missing, spike alerts can be false")


def stop_if_failed(checks: list[Check]) -> None:
    failed = [f"{check.name}: {check.detail}" for check in checks if check.severity == "stop" and not check.passed]
    if failed:
        raise QualityStop("; ".join(failed))


def add_to_star(cursor, rows: list[tuple]) -> Check:
    """Insert the rows, then prove that every table grew by exactly that many."""
    before = count_rows(cursor)
    marks = ", ".join(["%s"] * len(COLUMNS))
    for start in range(0, len(rows), BATCH):
        cursor.executemany(f"INSERT INTO stg_complaint VALUES ({marks})", rows[start:start + BATCH])
    if rows:
        run_sql_file(cursor, LOAD_SQL)
    after = count_rows(cursor)
    grew = {table: after[table] - before[table] for table in TABLES}
    return Check("count_reconciliation", "stop", all(growth == len(rows) for growth in grew.values()),
                 f"expected {len(rows)} new rows in each table, got {grew}")


def load_rows(cursor, run_date: date, days_dir: Path | None, run: dict) -> None:
    """The main work. It fills in `run` as it goes, so a failure can still report what it found."""
    try:
        days_dir = days_dir or prepare_archive()
    except UnicodeDecodeError:
        raise
    except ValueError as error:  # load.py raises this when columns are missing
        run["checks"].append(Check("required_columns", "stop", False, str(error)))
        stop_if_failed(run["checks"])
    run["checks"].append(Check("required_columns", "stop", True, f"all {len(COLUMNS)} columns are there"))

    counts = read_counts(days_dir)
    # Check the whole day, not only the new rows, so the share of bad rows is fair on a repeat run.
    good, bad, checks = check_rows(read_day(days_dir, run_date), run_date, longest_allowed(cursor))
    new = skip_loaded(cursor, good)
    run.update(rows_read=len(new) + len(bad), rows_rejected=len(bad), rejected=bad)
    run["checks"] += [*checks, check_volume(counts, run_date), check_no_date(counts),
                      check_earlier_days(cursor, counts, run_date)]
    stop_if_failed(run["checks"])

    run["checks"].append(add_to_star(cursor, new))
    stop_if_failed(run["checks"])
    run["rows_loaded"] = len(new)


def save_checks(cursor, run_id: int, checks: list[Check]) -> None:
    cursor.executemany(
        "INSERT INTO quality_result (run_id, check_name, severity, passed, detail) VALUES (%s, %s, %s, %s, %s)",
        [(run_id, check.name, check.severity, check.passed, check.detail[:500]) for check in checks])


def save_rejected(cursor, run_id: int, run_date: date, rejected: list[tuple]) -> None:
    """Write down each bad row once, even if the same day is run again."""
    cursor.execute("""SELECT r.complaint_id, r.reason FROM rejected_row r
                      JOIN pipeline_run p ON p.run_id = r.run_id WHERE p.run_date = %s""", (run_date,))
    known = set(cursor.fetchall())
    rows = [(complaint_id[:30], reason[:200]) for complaint_id, reason in rejected]
    cursor.executemany("INSERT INTO rejected_row (run_id, complaint_id, reason) VALUES (%s, %s, %s)",
                       [(run_id, *row) for row in rows if row not in known])


def finish_run(connection, run: dict, status: str, error_text: str | None = None) -> None:
    """Save the outcome in the same transaction as the data."""
    cursor = connection.cursor()
    save_checks(cursor, run["run_id"], run["checks"])
    save_rejected(cursor, run["run_id"], run["run_date"], run["rejected"])
    cursor.execute("""UPDATE pipeline_run SET status = %s, rows_read = %s, rows_loaded = %s, rows_rejected = %s,
                      finished_at = NOW(), error_text = %s WHERE run_id = %s""",
                   (status, run["rows_read"], run["rows_loaded"], run["rows_rejected"],
                    error_text and error_text[:1000], run["run_id"]))
    connection.commit()


def start_run(connection, run_date: date) -> dict:
    cursor = connection.cursor()
    # We hold the lock, so any run still marked "running" was cut off (for example a power cut).
    cursor.execute("""UPDATE pipeline_run SET status = 'failed', finished_at = NOW(),
                      error_text = 'The run was cut off before it finished' WHERE status = 'running'""")
    cursor.execute("INSERT INTO pipeline_run (run_date, status) VALUES (%s, 'running')", (run_date,))
    run_id = cursor.lastrowid
    connection.commit()
    return {"run_id": run_id, "run_date": run_date, "rows_read": 0, "rows_loaded": 0, "rows_rejected": 0,
            "checks": [], "rejected": []}


def load_day(connection, run_date: date, days_dir: Path | None = None) -> dict:
    """Check and load one day. On failure, undo everything, write down why, and raise the error."""
    run_date = date.fromisoformat(str(run_date))
    connection.commit()  # begin with a clean transaction
    cursor = connection.cursor()
    # A lock, so that two runs can never load at the same time.
    lock = f"pipeline_{get_one(cursor, 'SELECT DATABASE()')}"[:64]
    if get_one(cursor, "SELECT GET_LOCK(%s, 5)", (lock,)) != 1:
        raise RuntimeError("Another pipeline run is busy. Try again when it has finished.")
    try:
        run = start_run(connection, run_date)
        try:
            connection.start_transaction()
            load_rows(cursor, run_date, days_dir, run)
            finish_run(connection, run, "success")
        except Exception as error:
            connection.ping(reconnect=True)
            connection.rollback()
            run["rows_loaded"] = 0
            finish_run(connection, run, "failed", f"{type(error).__name__}: {error}")
            raise
    finally:
        connection.cursor().execute("DO RELEASE_LOCK(%s)", (lock,))
    return {
        "run_id": run["run_id"], "run_date": run_date.isoformat(), "status": "success",
        "rows_read": run["rows_read"], "rows_loaded": run["rows_loaded"], "rows_rejected": run["rows_rejected"],
        "warnings": [f"{check.name}: {check.detail}" for check in run["checks"] if not check.passed],
    }


def run_ai_step(connection, run_id: int, name: str, module: str, function: str, **arguments):
    """Run one AI step. The complaints are already saved, so a problem here is only a warning."""
    try:
        step = getattr(importlib.import_module(module), function)
        count = step(connection, **arguments)
        connection.commit()
        check = Check(name, "warn", True, f"{count} added")
    except (Exception, SystemExit) as error:  # SystemExit: "the topic model is missing" uses it
        connection.rollback()
        count, check = 0, Check(name, "warn", False, f"{type(error).__name__}: {error}")
    save_checks(connection.cursor(), run_id, [check])
    connection.commit()
    return count, None if check.passed else f"{name}: {check.detail}"


def label_complaints(connection, run_id: int):
    """Give a topic and urgency to complaints that have none. Uses the free model, never a paid one."""
    return run_ai_step(connection, run_id, "ai_labels", "copilot.ai.label", "label_new", provider="baseline")


def look_for_spikes(connection, run_id: int, run_date: date):
    return run_ai_step(connection, run_id, "spike_alerts", "copilot.ai.spikes", "find_spikes", up_to=run_date)


def run_day(connection, run_date: date, days_dir: Path | None = None) -> dict:
    """Do all the steps for one day and return what happened."""
    result = load_day(connection, run_date, days_dir)
    labels, label_warning = label_complaints(connection, result["run_id"])
    spikes, spike_warning = look_for_spikes(connection, result["run_id"], date.fromisoformat(result["run_date"]))
    result["warnings"] += [warning for warning in (label_warning, spike_warning) if warning]
    return {**result, "labels_added": labels, "spikes_found": spikes}


def main() -> None:
    parser = argparse.ArgumentParser(description="Replay archive complaints, one received-date at a time.")
    parser.add_argument("--date", type=date.fromisoformat, required=True, help="first day, like 2026-05-01")
    parser.add_argument("--days", type=int, default=1, help="how many days to run (default 1)")
    options = parser.parse_args()
    if options.days < 1:
        parser.error("--days must be 1 or more")

    connection = connect()
    try:
        for offset in range(options.days):
            day = options.date + timedelta(days=offset)
            try:
                result = run_day(connection, day)
            except Exception as error:
                raise SystemExit(f"{day}  FAILED, nothing from this day was saved. {type(error).__name__}: {error}")
            print(f"{day}  read {result['rows_read']:,}  loaded {result['rows_loaded']:,}  "
                  f"rejected {result['rows_rejected']:,}  labelled {result['labels_added']:,}  "
                  f"spikes {result['spikes_found']:,}", flush=True)
            for warning in result["warnings"]:
                print(f"            warning: {warning}", flush=True)
    finally:
        connection.close()


if __name__ == "__main__":
    main()
