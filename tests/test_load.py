"""Did every complaint arrive, exactly once, with nothing changed?"""
import hashlib

import pytest

from copilot.load import pick_sample


def test_exactly_20000_complaints_everywhere(fetch):
    for table in ("stg_complaint", "fact_complaint", "complaint_text"):
        assert fetch(f"SELECT COUNT(*) FROM {table}") == [(20_000,)], table


def test_same_complaints_and_same_text_as_the_files(fetch, sample):
    expected = {int(r.id): hashlib.sha256(r.text.encode()).hexdigest() for r in sample}
    assert dict(fetch("SELECT complaint_id, text_hash FROM complaint_text")) == expected


def test_no_empty_text(fetch):
    assert fetch("SELECT COUNT(*) FROM complaint_text WHERE TRIM(narrative) = ''") == [(0,)]


def test_star_gives_back_the_original_values(fetch, sample):
    """Join the whole star together again and compare every row with the file."""
    rows = fetch("""
        SELECT f.complaint_id, d.full_date, s.full_date, c.company_name, p.product, p.sub_product,
               i.issue, i.sub_issue, st.state, r.company_response, r.public_response, f.is_timely,
               f.is_servicemember, f.is_older_american, f.days_to_send, f.text_length
        FROM fact_complaint f
        JOIN dim_date d ON d.date_key = f.received_date_key
        JOIN dim_date s ON s.date_key = f.sent_date_key
        JOIN dim_company c ON c.company_key = f.company_key
        JOIN dim_product p ON p.product_key = f.product_key
        JOIN dim_issue i ON i.issue_key = f.issue_key
        JOIN dim_state st ON st.state_key = f.state_key
        JOIN dim_response r ON r.response_key = f.response_key""")
    actual = {r[0]: (str(r[1]), str(r[2]), r[3].casefold(), *r[4:14], r[14], r[15]) for r in rows}
    from datetime import date
    blank = lambda value: value or "Not given"
    expected = {
        int(r.id): (r.received, r.sent, r.company.casefold(), r.product, blank(r.sub_product), r.issue,
                    blank(r.sub_issue), blank(r.state), r.response, blank(r.public_response),
                    int(r.timely == "Yes"), int("Servicemember" in r.tags), int("Older American" in r.tags),
                    (date.fromisoformat(r.sent) - date.fromisoformat(r.received)).days, len(r.text))
        for r in sample
    }
    different = [(k, actual.get(k), v) for k, v in expected.items() if actual.get(k) != v]
    assert len(actual) == len(expected)
    assert not different, different[:3]


def test_calendar_has_no_missing_days(fetch):
    (days, span), = fetch("SELECT COUNT(*), DATEDIFF(MAX(full_date), MIN(full_date)) + 1 FROM dim_date")
    assert days == span


def test_sample_is_repeatable_and_ignores_input_order():
    rows = [(str(n),) for n in range(100)]
    first = pick_sample(rows, 10, seed=42)
    assert first == pick_sample(rows[::-1], 10, seed=42)
    assert first != pick_sample(rows, 10, seed=43)
    assert len(set(first)) == 10


def test_sample_refuses_when_there_is_too_little_data():
    with pytest.raises(ValueError, match="found only 5"):
        pick_sample([(str(n),) for n in range(5)], 10, seed=42)
