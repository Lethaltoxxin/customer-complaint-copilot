"""Find days when a topic suddenly got many more complaints than usual.

Run:  python -m copilot.ai.spikes            (label the complaints first)

For each topic and day:
1. Take the same weekday in the 8 weeks before. Mondays are compared only with Mondays.
2. Correct for how much data each day has: if today has twice as many complaints on all
   OTHER topics, we also expect twice as many on this topic.
3. z = (seen - expected) / normal up-and-down. Alert if z >= 3 and there are at least 10 complaints.

Gaps in the data: the CFPB file has days with almost nothing (8 May 2026) and days half loaded.
A missing day is not a zero. A past day is used only if its other topics had between a third and
three times today's number. With fewer than 3 such days we say nothing, so the first 3 weeks
can never give an alert.

copied_share = the part of today's complaints whose text was also used by another complaint up to
that day. A high share means a copied letter going around, not always a new problem at a company.
"""
import argparse
from collections import Counter, defaultdict
from datetime import date, timedelta
from statistics import mean, stdev

from copilot.ai.label import VERSIONS
from copilot.config import connect

WEEKS_BACK = 8
MIN_DAYS = 3
MIN_COMPLAINTS = 10
MIN_Z = 3.0
MAX_VOLUME_CHANGE = 3


def expected_count(topic, day, counts, totals):
    """Return (expected, normal up-and-down), or None if there are not enough days to compare with."""
    others_today = totals[day] - counts[day][topic]
    past = []
    for week in range(1, WEEKS_BACK + 1):
        old = day - timedelta(weeks=week)
        if totals[old] == 0:
            continue                               # no data that day
        others_old = totals[old] - counts[old][topic]
        if others_today == others_old == 0:
            change = 1                             # only one topic exists, nothing to correct with
        elif others_today == 0 or others_old == 0:
            continue
        else:
            change = others_today / others_old
        if 1 / MAX_VOLUME_CHANGE <= change <= MAX_VOLUME_CHANGE:
            past.append(counts[old][topic] * change)
    if len(past) < MIN_DAYS:
        return None
    expected = mean(past)
    # Small counts jump around by chance by about their square root, so never go below that.
    return expected, max(stdev(past), expected ** 0.5, 1.0)


def spikes_in(complaints) -> list[tuple]:
    """complaints = (day, topic, text_hash). Returns (day, topic, seen, expected, z, copied_share)."""
    counts, totals, hashes = defaultdict(Counter), Counter(), defaultdict(list)
    for day, topic, text_hash in complaints:
        counts[day][topic] += 1
        totals[day] += 1
        hashes[day].append((topic, text_hash))
    found, seen_texts = [], Counter()
    for day in sorted(hashes):
        seen_texts.update(text_hash for _, text_hash in hashes[day])
        for topic, seen in sorted(counts[day].items()):
            normal = expected_count(topic, day, counts, totals)
            if seen < MIN_COMPLAINTS or normal is None:
                continue
            z = (seen - normal[0]) / normal[1]
            if z >= MIN_Z:
                copied = sum(t == topic and seen_texts[h] > 1 for t, h in hashes[day])
                found.append((day, topic, seen, round(normal[0], 2), round(z, 2), round(copied / seen, 4)))
    return found


def find_spikes(connection, up_to=None) -> int:
    """Check every day up to the given date, save the alerts, and return how many are new."""
    up_to = up_to or date.max
    connection.commit()
    cursor = connection.cursor()
    cursor.execute(
        "SELECT d.full_date, a.topic, t.text_hash FROM ai_label a "
        "JOIN fact_complaint f ON f.complaint_id = a.complaint_id "
        "JOIN dim_date d ON d.date_key = f.received_date_key "
        "JOIN complaint_text t ON t.complaint_id = a.complaint_id "
        "WHERE a.provider = 'baseline' AND a.prompt_version = %s AND d.full_date <= %s",
        (VERSIONS["baseline"], up_to))
    found = spikes_in(cursor.fetchall())
    cursor.execute("SELECT alert_date, topic FROM spike_alert WHERE alert_date <= %s", (up_to,))
    old = set(cursor.fetchall())
    for gone in old - {(spike[0], spike[1]) for spike in found}:   # no longer true after more data came in
        cursor.execute("DELETE FROM spike_alert WHERE alert_date = %s AND topic = %s", gone)
    for spike in found:
        cursor.execute(
            "INSERT INTO spike_alert (alert_date, topic, observed, expected, z_score, copied_share) "
            "VALUES (%s, %s, %s, %s, %s, %s) AS new ON DUPLICATE KEY UPDATE observed = new.observed, "
            "expected = new.expected, z_score = new.z_score, copied_share = new.copied_share", spike)
    connection.commit()
    return sum((spike[0], spike[1]) not in old for spike in found)


def main() -> None:
    parser = argparse.ArgumentParser(description="Find unusual jumps in complaint topics.")
    parser.add_argument("--up-to", type=date.fromisoformat, help="last day to check, like 2026-07-15")
    options = parser.parse_args()
    connection = connect()
    print(f"new alerts: {find_spikes(connection, options.up_to)}")
    cursor = connection.cursor()
    cursor.execute("SELECT alert_date, topic, observed, expected, z_score, copied_share FROM spike_alert ORDER BY alert_date")
    for day, topic, seen, expected, z, copied in cursor.fetchall():
        print(f"{day}  {topic:<30} seen {seen:>4}  expected {expected:>7}  z {z:>5}  copied {copied:.0%}")
    connection.close()


if __name__ == "__main__":
    main()
