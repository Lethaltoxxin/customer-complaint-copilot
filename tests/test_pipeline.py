"""Tests for the daily pipeline, using small made-up archives and the separate test database."""
import csv
import importlib
import io
import os
import sys
import threading
import types
import zipfile
from datetime import date, timedelta

import pytest

from copilot.config import connect
from copilot.load import COLUMNS, build
from copilot.migrate import migrate
from copilot.pipeline import archive, daily, quality

TEST_DATABASE = os.getenv("MYSQL_TEST_DATABASE", "complaint_copilot_test")
DAY = date(2026, 6, 15)
OLD = "2026-05-30"
LONGEST = [None] * len(COLUMNS)


def complaint(number, **changes):
    values = {
        "id": str(number), "received": DAY.isoformat(), "product": "Mortgage", "sub_product": "FHA mortgage",
        "issue": "Trouble", "sub_issue": "", "text": f"Words {number}", "public": "", "company": "Test Bank",
        "state": "TX", "zip": "770XX", "tags": "", "via": "Web", "sent": DAY.isoformat(),
        "response": "Closed with explanation", "timely": "Yes",
    }
    return tuple({**values, **changes}.values())


def many(count, start=100, **changes):
    return [complaint(number, **changes) for number in range(start, start + count)]


def make_archive(folder, rows, columns=COLUMNS):
    """Write a real zip like the CFPB one, and split it into day files."""
    folder.mkdir(parents=True, exist_ok=True)
    text = io.StringIO(newline="")
    csv.writer(text).writerows([columns, *rows])
    with zipfile.ZipFile(folder / "made_up.zip", "w") as zipped:
        zipped.writestr("made_up.csv", text.getvalue().encode("utf-8-sig"))
    return archive.prepare_archive(folder, folder / "interim", ["made_up.zip"])


@pytest.fixture
def db():
    """A star with one old complaint, and empty pipeline tables."""
    connection = connect(TEST_DATABASE)
    build(connection, [complaint(1, received=OLD, sent=OLD)])
    migrate(connection)
    cursor = connection.cursor()
    for table in ("pipeline_run", "quality_result", "rejected_row", "ai_label", "spike_alert"):
        cursor.execute(f"DELETE FROM {table}")
    connection.commit()
    yield connection
    connection.rollback()
    connection.close()


@pytest.fixture(autouse=True)
def no_ai(monkeypatch):
    """The AI steps have their own tests. Here they are simple stand-ins."""
    label, spikes = types.ModuleType("copilot.ai.label"), types.ModuleType("copilot.ai.spikes")
    label.label_new = lambda connection, provider: 0
    spikes.find_spikes = lambda connection, up_to: 0
    monkeypatch.setitem(sys.modules, "copilot.ai.label", label)
    monkeypatch.setitem(sys.modules, "copilot.ai.spikes", spikes)
    return label, spikes


def ask(sql):
    """Ask through a second connection, so only truly saved data is seen."""
    connection = connect(TEST_DATABASE)
    cursor = connection.cursor()
    cursor.execute(sql)
    rows = cursor.fetchall()
    connection.close()
    return rows


def star_counts():
    return [ask(f"SELECT COUNT(*) FROM {table}")[0][0]
            for table in ("stg_complaint", "fact_complaint", "complaint_text")]


# --- loading ---

def test_a_day_is_added_to_the_star(db, tmp_path):
    days = make_archive(tmp_path, [
        complaint(2, company="New Bank", product="Card", sub_product="", state="", tags="Older American, Servicemember"),
        complaint(3, issue="New issue", public="Said sorry", response="Closed with monetary relief", timely="No"),
        complaint(4, received="2026-06-16", sent="2026-06-16"),  # another day: must stay out
    ])
    result = daily.run_day(db, DAY, days)
    assert (result["status"], result["rows_read"], result["rows_loaded"], result["rows_rejected"]) == ("success", 2, 2, 0)
    assert star_counts() == [3, 3, 3]
    assert ask("""SELECT c.company_name, p.product, p.sub_product, s.state, f.is_timely, f.is_servicemember,
                         f.is_older_american FROM fact_complaint f JOIN dim_company c USING (company_key)
                  JOIN dim_product p USING (product_key) JOIN dim_state s USING (state_key)
                  WHERE complaint_id = 2""") == [("New Bank", "Card", "Not given", "Not given", 1, 1, 1)]
    assert ask("""SELECT r.public_response, r.got_money_back, f.is_timely FROM fact_complaint f
                  JOIN dim_response r USING (response_key) WHERE complaint_id = 3""") == [("Said sorry", 1, 0)]


def test_calendar_grows_both_ways_without_gaps(db, tmp_path):
    days = make_archive(tmp_path, [complaint(2, sent="2026-06-20"),
                                   complaint(3, received="2026-05-28", sent="2026-05-29")])
    daily.run_day(db, DAY, days)
    daily.run_day(db, date(2026, 5, 28), days)
    [(first, last, count)] = ask("SELECT MIN(full_date), MAX(full_date), COUNT(*) FROM dim_date")
    assert (first, last) == (date(2026, 5, 28), date(2026, 6, 20))
    assert count == (last - first).days + 1


def test_adding_day_by_day_gives_the_same_star_as_loading_all_at_once(db, tmp_path):
    old = complaint(1, received=OLD, sent=OLD)
    rows = [complaint(2, sent="2026-06-18", company="TEST BANK"), complaint(3, state="", sub_product=""),
            complaint(4, received="2026-06-16", sent="2026-06-16", public="Said sorry", tags="Servicemember"),
            complaint(5, received="2026-06-16", sent="2026-06-17", issue="Other", text="emoji 😀")]
    everything = """SELECT f.complaint_id, a.full_date, b.full_date, LOWER(company_name), product, sub_product, issue,
                           sub_issue, state, company_response, public_response, got_money_back, is_timely,
                           is_servicemember, is_older_american, days_to_send, text_length, narrative, text_hash
                    FROM fact_complaint f JOIN dim_date a ON a.date_key = received_date_key
                    JOIN dim_date b ON b.date_key = sent_date_key JOIN dim_company USING (company_key)
                    JOIN dim_product USING (product_key) JOIN dim_issue USING (issue_key)
                    JOIN dim_state USING (state_key) JOIN dim_response USING (response_key)
                    JOIN complaint_text t ON t.complaint_id = f.complaint_id ORDER BY 1"""
    days = make_archive(tmp_path, rows)
    daily.run_day(db, DAY, days)
    daily.run_day(db, DAY + timedelta(days=1), days)
    day_by_day = ask(everything)
    db.commit()
    build(db, [old, *rows])
    assert len(day_by_day) == 5
    assert day_by_day == ask(everything)


def test_running_a_day_twice_adds_nothing(db, tmp_path):
    days = make_archive(tmp_path, [*many(40), complaint(2, timely="Maybe")])
    first = daily.run_day(db, DAY, days)
    counts = star_counts()
    dimensions = [ask(f"SELECT COUNT(*) FROM {name}") for name in ("dim_date", "dim_company", "dim_issue")]
    second = daily.run_day(db, DAY, days)
    assert (first["rows_loaded"], first["rows_rejected"]) == (40, 1)
    assert (second["status"], second["rows_loaded"]) == ("success", 0)
    assert star_counts() == counts
    assert dimensions == [ask(f"SELECT COUNT(*) FROM {name}") for name in ("dim_date", "dim_company", "dim_issue")]
    assert ask("SELECT COUNT(*) FROM rejected_row") == [(1,)]  # the bad row is written down once


def test_complaints_already_in_the_star_are_skipped(db, tmp_path):
    days = make_archive(tmp_path, [complaint(1, text="changed"), complaint(2)])
    assert daily.run_day(db, DAY, days)["rows_loaded"] == 1
    assert ask("SELECT narrative FROM complaint_text WHERE complaint_id = 1") == [("Words 1",)]


def test_a_day_with_no_complaints_is_fine(db, tmp_path):
    days = make_archive(tmp_path, [complaint(2)])
    result = daily.run_day(db, date(2026, 7, 1), days)
    assert (result["status"], result["rows_read"]) == ("success", 0)
    assert any("outside the archive" in warning for warning in result["warnings"])
    assert star_counts() == [1, 1, 1]


# --- bad rows and failures ---

def test_bad_rows_are_set_aside_and_the_rest_continue(db, tmp_path):
    bad = [complaint("", text="no id"), complaint(3, sent="2026-06-01"), complaint(4, product="x" * 101)]
    days = make_archive(tmp_path, many(97) + bad)
    result = daily.run_day(db, DAY, days)
    assert (result["rows_read"], result["rows_loaded"], result["rows_rejected"]) == (100, 97, 3)
    assert ask("SELECT complaint_id, reason FROM rejected_row ORDER BY complaint_id") == [
        ("", "blank complaint ID"), ("3", "sent to the company before it was received"),
        ("4", "Product is longer than 100 characters")]


def test_too_many_bad_rows_stop_the_day(db, tmp_path):
    days = make_archive(tmp_path, many(9) + [complaint(2, timely="Maybe")])
    with pytest.raises(quality.QualityStop, match="bad_row_share"):
        daily.run_day(db, DAY, days)
    assert star_counts() == [1, 1, 1]
    [(status, loaded, rejected, error)] = ask("SELECT status, rows_loaded, rows_rejected, error_text FROM pipeline_run")
    assert (status, loaded, rejected) == ("failed", 0, 1)
    assert "10.0% of the day is bad" in error
    assert ask("SELECT severity FROM quality_result WHERE check_name = 'bad_row_share' AND passed = 0") == [("stop",)]


def test_a_failure_half_way_leaves_nothing_behind(db, tmp_path, monkeypatch):
    broken = tmp_path / "broken.sql"
    broken.write_text(daily.LOAD_SQL.read_text(encoding="utf-8") + "\nINSERT INTO no_such_table VALUES (1);",
                      encoding="utf-8")
    days = make_archive(tmp_path, [complaint(2, company="New Bank")])
    with monkeypatch.context() as patch:
        patch.setattr(daily, "LOAD_SQL", broken)
        with pytest.raises(Exception, match="no_such_table"):
            daily.run_day(db, DAY, days)
    assert star_counts() == [1, 1, 1]
    assert ask("SELECT COUNT(*) FROM dim_company WHERE company_name = 'New Bank'") == [(0,)]
    [(status, error, finished)] = ask("SELECT status, error_text, finished_at FROM pipeline_run")
    assert status == "failed" and "no_such_table" in error and finished
    assert daily.run_day(db, DAY, days)["rows_loaded"] == 1  # the same day works after the repair


def test_rows_lost_in_a_join_are_noticed(db, tmp_path, monkeypatch):
    sql = daily.LOAD_SQL.read_text(encoding="utf-8")
    forgets_companies = tmp_path / "forgets.sql"
    start, end = sql.index("INSERT INTO dim_company"), sql.index("INSERT INTO dim_product")
    forgets_companies.write_text(sql[:start] + sql[end:], encoding="utf-8")
    monkeypatch.setattr(daily, "LOAD_SQL", forgets_companies)
    days = make_archive(tmp_path, [complaint(2), complaint(3, company="New Bank")])
    with pytest.raises(quality.QualityStop, match="count_reconciliation"):
        daily.run_day(db, DAY, days)
    assert star_counts() == [1, 1, 1]


def test_missing_columns_stop_the_day(db, tmp_path, monkeypatch):
    def changed_layout():
        return make_archive(tmp_path, [complaint(2)], columns=["Complaint number", *COLUMNS[1:]])
    monkeypatch.setattr(daily, "prepare_archive", changed_layout)
    with pytest.raises(quality.QualityStop, match="missing.*Complaint ID"):
        daily.run_day(db, DAY)
    assert ask("SELECT status FROM pipeline_run") == [("failed",)]
    assert ask("SELECT check_name, severity, passed FROM quality_result") == [("required_columns", "stop", 0)]


def test_a_run_that_was_cut_off_is_marked_failed_next_time(db, tmp_path):
    db.cursor().execute("INSERT INTO pipeline_run (run_date, status) VALUES ('2026-06-14', 'running')")
    daily.run_day(db, DAY, make_archive(tmp_path, [complaint(2)]))
    assert ask("SELECT status, error_text FROM pipeline_run ORDER BY run_id") == [
        ("failed", "The run was cut off before it finished"), ("success", None)]


def test_two_runs_at_the_same_time_do_not_double_load(db, tmp_path):
    days = make_archive(tmp_path, many(200))
    results = []

    def run():
        connection = connect(TEST_DATABASE)
        results.append(daily.load_day(connection, DAY, days)["rows_loaded"])
        connection.close()

    threads = [threading.Thread(target=run) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert sorted(results) == [0, 200]
    assert star_counts() == [201, 201, 201]


def test_all_checks_are_recorded(db, tmp_path):
    run_id = daily.run_day(db, DAY, make_archive(tmp_path, [complaint(2)]))["run_id"]
    names = {name for (name,) in ask(f"SELECT check_name FROM quality_result WHERE run_id = {run_id}")}
    assert names == {*quality.ROW_CHECKS, "required_columns", "bad_row_share", "volume", "archive_dates",
                     "earlier_days_loaded", "count_reconciliation", "ai_labels", "spike_alerts"}


# --- the AI steps ---

def test_ai_steps_are_called_with_the_right_values(db, tmp_path, no_ai):
    label, spikes = no_ai
    seen = []
    label.label_new = lambda connection, provider: seen.append(provider) or 5
    spikes.find_spikes = lambda connection, up_to: seen.append(up_to) or 2
    result = daily.run_day(db, DAY, make_archive(tmp_path, [complaint(2)]))
    assert seen == ["baseline", DAY]
    assert (result["labels_added"], result["spikes_found"]) == (5, 2)


@pytest.mark.parametrize("kind", [RuntimeError, SystemExit])  # a missing model raises SystemExit
def test_an_ai_problem_is_a_warning_and_the_complaints_stay(db, tmp_path, no_ai, kind):
    def broken(connection, provider):
        raise kind("model file is missing")
    no_ai[0].label_new = broken
    result = daily.run_day(db, DAY, make_archive(tmp_path, [complaint(2)]))
    assert result["status"] == "success" and result["rows_loaded"] == 1
    assert any("model file is missing" in warning for warning in result["warnings"])
    assert star_counts() == [2, 2, 2]
    assert ask("SELECT severity, passed FROM quality_result WHERE check_name = 'ai_labels'") == [("warn", 0)]


def test_missing_ai_module_is_a_clear_warning(db, tmp_path, monkeypatch):
    monkeypatch.setitem(sys.modules, "copilot.ai.label", None)  # makes the import fail
    result = daily.run_day(db, DAY, make_archive(tmp_path, [complaint(2)]))
    assert result["labels_added"] == 0
    assert any(warning.startswith("ai_labels: ") for warning in result["warnings"])


# --- quality rules, without a database ---

@pytest.mark.parametrize("changes, reason", [
    ({"id": ""}, "blank complaint ID"),
    ({"text": "   "}, "blank complaint text"),
    ({"id": "12a"}, "not a valid number"),
    ({"id": "²"}, "not a valid number"),
    ({"id": "0"}, "not a valid number"),
    ({"id": "4294967296"}, "not a valid number"),
    ({"received": "15/06/2026"}, "received date"),
    ({"received": "20260615"}, "received date"),
    ({"sent": ""}, "sent date cannot be read"),
    ({"sent": "2026-06-31"}, "sent date cannot be read"),
    ({"sent": "2026-06-14"}, "before it was received"),
    ({"sent": "2099-01-01"}, "more than a year later"),
    ({"timely": "yes"}, "not Yes or No"),
    ({"timely": ""}, "not Yes or No"),
    ({"response": "Closed with a smile"}, "unknown company response"),
])
def test_each_bad_row_gets_the_right_reason(changes, reason):
    number = changes.pop("id", 7)
    good, bad, _ = quality.check_rows([complaint(number, **changes)], DAY, LONGEST)
    assert good == []
    assert reason in bad[0][1]


def test_same_id_twice_keeps_the_first_even_with_extra_zeros():
    good, bad, _ = quality.check_rows([complaint(7), complaint("007", text="copy")], DAY, LONGEST)
    assert [row[0] for row in good] == ["7"]
    assert bad == [("007", "same complaint ID appears twice")]


def test_exactly_the_limit_is_allowed_and_one_more_is_not():
    def share_passes(bad_count):
        rows = many(100 - bad_count) + many(bad_count, start=900, timely="?")
        return quality.check_rows(rows, DAY, LONGEST)[2][-1].passed
    assert share_passes(5) and not share_passes(6)


@pytest.mark.parametrize("today, passed", [(100, True), (50, True), (49, False), (200, True), (201, False), (0, False)])
def test_volume_is_compared_with_the_same_weekday(today, passed):
    counts = {(DAY - timedelta(weeks=weeks)).isoformat(): 100 for weeks in (1, 2, 3, 4)}
    counts[(DAY - timedelta(days=1)).isoformat()] = 3  # a quiet Sunday must not matter
    counts[DAY.isoformat()] = today
    assert quality.check_volume(counts, DAY).passed is passed


def test_early_days_have_nothing_to_compare_with():
    assert quality.check_volume({DAY.isoformat(): 5}, DAY).passed


# --- the day files ---

def test_archive_keeps_every_complaint_even_without_a_date(tmp_path):
    folder = make_archive(tmp_path, [complaint(2), complaint(3, received="soon"), complaint(4, received="2026-06-16")])
    counts = archive.read_counts(folder)
    assert counts == {"2026-06-15": 1, "2026-06-16": 1, "no_date": 1}
    assert not quality.check_no_date(counts).passed
    assert archive.read_day(folder, DAY) == [complaint(2)]
    assert archive.read_day(folder, date(2030, 1, 1)) == []


def test_archive_is_built_once_and_again_only_when_the_file_changes(tmp_path):
    first = make_archive(tmp_path, [complaint(2)])
    written = (first / "counts.json").stat().st_mtime_ns
    again = archive.prepare_archive(tmp_path, tmp_path / "interim", ["made_up.zip"])
    assert again == first and (first / "counts.json").stat().st_mtime_ns == written
    assert make_archive(tmp_path, [complaint(2), complaint(3)]) != first


def test_missing_archive_says_what_to_do(tmp_path):
    with pytest.raises(FileNotFoundError, match="python -m copilot.download"):
        archive.prepare_archive(tmp_path, tmp_path / "interim", ["nothing.zip"])


def test_command_line_refuses_zero_days(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["daily", "--date", "2026-06-15", "--days", "0"])
    with pytest.raises(SystemExit):
        importlib.import_module("copilot.pipeline.daily").main()
