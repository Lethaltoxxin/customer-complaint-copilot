"""Spike alerts on made-up days, where we know the right answer."""
from datetime import date, timedelta

from test_edge_cases import TEST_DATABASE, complaint

from copilot.ai.label import VERSIONS
from copilot.ai.spikes import find_spikes, spikes_in
from copilot.config import connect
from copilot.load import build

START = date(2026, 1, 5)   # a Monday
SPIKE_DAY = START + timedelta(days=42)


def series(days=60, normal=20, spike=None, letter=False, skip=(), other=30):
    """Every day: `normal` fraud complaints and `other` fee complaints. On SPIKE_DAY: `spike` fraud ones."""
    rows = []
    for n in range(days):
        day = START + timedelta(days=n)
        if day in skip:
            continue
        fraud = spike if spike and day == SPIKE_DAY else normal
        for i in range(fraud):
            copied = letter and day == SPIKE_DAY and i >= normal
            rows.append((day, "fraud_or_scam", "same letter" if copied else f"fraud {day} {i}"))
        rows += [(day, "fees_or_interest", f"fees {day} {i}") for i in range(other)]
    return rows


def test_planted_spike_is_found_only_on_its_day():
    # By hand: expected 20, normal up-and-down = square root of 20 = 4.47, z = (60 - 20) / 4.47 = 8.94
    assert spikes_in(series(spike=60)) == [(SPIKE_DAY, "fraud_or_scam", 60, 20.0, 8.94, 0.0)]


def test_flat_series_gives_no_alert():
    assert spikes_in(series()) == []


def test_copied_letter_spike_is_marked():
    [(day, topic, seen, _, _, copied)] = spikes_in(series(spike=60, letter=True))
    assert (day, topic, seen) == (SPIKE_DAY, "fraud_or_scam", 60)
    assert copied == round(40 / 60, 4)


def test_small_numbers_give_no_alert():
    assert spikes_in(series(normal=1, spike=9)) == []


def test_busy_day_for_all_topics_is_not_a_spike():
    """For example a day that is fully loaded while older days hold only a part of the complaints."""
    rows = series()
    rows += [(day, topic, text + " more") for day, topic, text in rows if day == SPIKE_DAY]
    assert spikes_in(rows) == []


def test_missing_days_are_not_counted_as_zero():
    gaps = {SPIKE_DAY - timedelta(weeks=week) for week in (1, 2)}
    assert spikes_in(series(skip=gaps)) == []
    [found] = spikes_in(series(spike=60, skip=gaps))
    assert found[3] == 20.0   # still expects 20, not less


def test_too_little_history_gives_no_alert():
    gaps = {SPIKE_DAY - timedelta(weeks=week) for week in (1, 2, 3, 4)}   # only 2 Mondays are left
    assert spikes_in(series(spike=60, skip=gaps)) == []


def test_one_single_topic_works_too():
    assert len(spikes_in(series(spike=60, other=0))) == 1


def test_alerts_are_saved_once_and_removed_when_no_longer_true():
    connection = connect(TEST_DATABASE)
    rows = series(days=43, normal=3, spike=15, other=4)
    build(connection, [complaint(n, received=str(day), sent=str(day), text=text)
                       for n, (day, _, text) in enumerate(rows, 1)])
    cursor = connection.cursor(buffered=True)
    cursor.execute("DELETE FROM ai_label")
    cursor.execute("DELETE FROM spike_alert")
    cursor.executemany(
        "INSERT INTO ai_label (complaint_id, provider, prompt_version, model, topic, urgency, confidence) "
        "VALUES (%s, 'baseline', %s, 'test', %s, 'low', 1)",
        [(n, VERSIONS["baseline"], topic) for n, (_, topic, _) in enumerate(rows, 1)])
    connection.commit()

    assert find_spikes(connection, up_to=SPIKE_DAY - timedelta(days=1)) == 0
    assert find_spikes(connection, up_to=SPIKE_DAY) == 1
    assert find_spikes(connection) == 0                      # the second time nothing is new
    cursor.execute("SELECT alert_date, topic, observed FROM spike_alert")
    assert cursor.fetchall() == [(SPIKE_DAY, "fraud_or_scam", 15)]

    cursor.execute("DELETE FROM ai_label WHERE topic = 'fraud_or_scam'")   # as if those labels were wrong
    connection.commit()
    find_spikes(connection)
    cursor.execute("SELECT COUNT(*) FROM spike_alert")
    assert cursor.fetchone() == (0,)
    connection.close()
