"""The measuring itself must be right: numbers checked by hand, a fair split, and honest gold rules."""
import csv
import json

import pytest
from test_edge_cases import TEST_DATABASE

from copilot.ai import evaluate, label_sheet
from copilot.ai.data import Complaint, make_complaint, read_all_rows, split, text_key
from copilot.ai.taxonomy import ISSUE_TO_TOPIC, TOPICS
from copilot.ai.train import INFO_FILE
from copilot.config import connect
from copilot.migrate import migrate


def test_score_by_hand():
    truth = ["a", "a", "a", "b", "b", "c"]
    guess = ["a", "a", "b", "b", "c", "a"]
    result = evaluate.score(truth, guess, ["a", "b", "c", "never used"])
    # a: said 3 times, right 2 -> precision 2/3. Real a: 3, found 2 -> recall 2/3. F1 2/3.
    # b: said 2, right 1 -> 1/2. Real 2, found 1 -> 1/2. F1 1/2.   c: said 1, right 0 -> all 0.
    assert result["rows"] == [("a", pytest.approx(2 / 3), pytest.approx(2 / 3), pytest.approx(2 / 3), 3),
                              ("b", 0.5, 0.5, 0.5, 2), ("c", 0, 0, 0, 1)]
    assert result["macro"][2] == pytest.approx((2 / 3 + 1 / 2 + 0) / 3)
    assert result["accuracy"] == 0.5


def test_confusions_by_hand():
    truth, guess = ["a", "a", "a", "b"], ["b", "b", "a", "a"]
    assert evaluate.confusions(truth, guess) == [("a", "b", 2, 2 / 3), ("b", "a", 1, 1.0)]


def raw_row(number, text):
    return (str(number), "2026-05-30", "Mortgage", "", "Fraud or scam", "", text)


def test_no_test_text_leaks_into_training():
    rows = [raw_row(n, f"complaint about {'abcdefghij'[n % 10] * 3} {'klmnopqrst'[n // 10] * 3}") for n in range(60)]
    rows += [raw_row(100 + n, "Same LETTER on XX/XX/2026, amount {$%d.00}" % n) for n in range(20)]
    test, train = split(rows, size=30, seed=1)
    assert len(test) == 30 and train
    assert not {item.id for item in test} & {item.id for item in train}
    assert not {text_key(item.text) for item in test} & {text_key(item.text) for item in train}
    assert any("LETTER" in item.text for item in test)       # so the letter was really tested
    assert not any("LETTER" in item.text for item in train)


def test_the_saved_model_was_trained_without_leaks(raw_rows):
    """The same check on the real data (about a minute)."""
    rows = read_all_rows()
    test, train = split(rows)
    assert [item.id for item in test] == [int(row[0]) for row in raw_rows]
    assert not {item.id for item in test} & {item.id for item in train}
    assert not {item.text for item in test} & {item.text for item in train}
    assert not {text_key(item.text) for item in test} & {text_key(item.text) for item in train}
    assert json.loads(INFO_FILE.read_text(encoding="utf-8"))["training_complaints"] == len(train)
    assert {row[4] for row in rows} == set(ISSUE_TO_TOPIC)   # every box in the files has a topic


def test_text_key_ignores_numbers_and_blanks_but_not_words():
    assert text_key("Paid $5 on XX/XX/2026!") == text_key("paid  on xx/xx/xxxx")
    assert text_key("I paid") != text_key("I refused")


def test_label_set_file_is_exactly_what_pick_chooses(raw_rows):
    """The app, the sheet and the evaluation share this list. If this fails, do not make a new
    file after people have started labelling: their labels would no longer count."""
    complaints = [make_complaint(row) for row in raw_rows]
    ids = label_sheet.label_ids()
    assert ids == [item.id for item in label_sheet.pick(complaints)]
    assert len(ids) == len(set(ids)) == label_sheet.SHEET_SIZE == 200
    chosen = {item.id: item for item in complaints if item.id in set(ids)}
    assert len({text_key(item.text) for item in chosen.values()}) == 200
    for topic in TOPICS:
        assert sum(item.topic == topic for item in chosen.values()) == 20


def test_label_ids_gives_a_copy_that_callers_may_change():
    label_sheet.label_ids().clear()
    assert len(label_sheet.label_ids()) == 200


def test_sheet_round_trip(tmp_path):
    path = tmp_path / "sheet.csv"
    label_sheet.write_sheet([Complaint(1, "=SUM(A1)", "other"), Complaint(2, 'He said "no",\nthen left', "other"),
                             Complaint(3, "third", "other")], path)
    with path.open(encoding="utf-8-sig", newline="") as file:
        rows = list(csv.DictReader(file))
    assert all(row["topic"] == row["urgency"] == "" for row in rows)     # nothing is filled in for the person
    assert "other" not in path.read_text(encoding="utf-8-sig")            # and the silver label is not shown
    assert rows[0]["text"] == "'=SUM(A1)" and rows[1]["text"] == 'He said "no",\nthen left'
    assert label_sheet.read_sheet(path) == ([], [])
    with pytest.raises(SystemExit, match="already exists"):
        label_sheet.write_sheet([], path)

    rows[0].update(topic=" Other ", urgency="LOW")
    rows[1].update(topic="nonsense", urgency="low")
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, label_sheet.COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    good, problems = label_sheet.read_sheet(path)
    assert good == [(1, "other", "low")] and len(problems) == 1


@pytest.fixture
def connection():
    connection = connect(TEST_DATABASE)
    migrate(connection)
    connection.cursor().execute("DELETE FROM human_label")
    connection.commit()
    yield connection
    connection.close()


def test_gold_counts_only_the_shared_list_and_the_newest_label(connection):
    first, second = label_sheet.label_ids()[:2]
    label_sheet.save_human_labels(connection, [(first, "other", "low"), (1, "other", "low")], "ana")
    connection.cursor().execute("UPDATE human_label SET labeled_at = '2026-01-01'")
    label_sheet.save_human_labels(connection, [(first, "fraud_or_scam", "high"), (second, "other", "low")], "ben")
    assert evaluate.read_gold(connection) == {first: ("fraud_or_scam", "high"), second: ("other", "low")}
    label_sheet.save_human_labels(connection, [(second, "other", "medium")], "ben")   # ben changes his mind
    assert evaluate.read_gold(connection)[second] == ("other", "medium")


def test_gold_section_waits_for_200_labels_and_then_counts():
    ids = range(200)
    topics = {i: "other" for i in ids}
    urgency = {i: "low" if i < 150 else "high" for i in ids}
    gold = {i: ("other", "low") for i in ids}
    assert "Not available: 0 of 200 labelled" in evaluate.gold_section({}, topics, urgency)
    almost = {i: gold[i] for i in range(199)}
    assert "Not available: 199 of 200 labelled" in evaluate.gold_section(almost, topics, urgency)
    full = evaluate.gold_section(gold, topics, urgency)
    assert "Not available" not in full
    assert "**100.0%**" in full and "**75.0%**" in full    # topic all right, urgency right for 150 of 200


def test_report_compares_with_always_guessing_the_biggest_topic():
    complaints = [Complaint(n, f"text {word}", topic) for n, (word, topic) in enumerate(
        [("a", "other"), ("b", "other"), ("c", "other"), ("d", "fraud_or_scam")])]
    guesses = ["other", "other", "fraud_or_scam", "fraud_or_scam"]
    text = evaluate.write_report(complaints, guesses, [0.9, 0.9, 0.2, 0.9], "test", {}, {}, "note")
    assert "| Topic model | 75.0% |" in text and '| Always guess "other" | 75.0% | 0.429 |' in text   # F1 (6/7 + 0) / 2
    assert "0 of 200 labelled" in text and "Not measured. note" in text
