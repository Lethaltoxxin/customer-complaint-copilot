"""Check all 20 SQL answers against a second calculation written in plain Python.

The Python side reads the original files, never the database. If the SQL joins or
counts wrongly, the two sides disagree and the test fails.
"""
import re
from collections import Counter, defaultdict
from datetime import date, timedelta
from decimal import Decimal

import pytest

from copilot.questions import answer, header, question_files

PATHS = {path.stem[:3]: path for path in question_files()}
WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
MONEY = "Closed with monetary relief"


def pct(part, whole):
    return 100 * part / whole


def by_size(counter):
    return sorted(counter.items(), key=lambda kv: (-kv[1], kv[0].casefold()))


def groups(rows, field):
    result = defaultdict(list)
    for row in rows:
        result[getattr(row, field)].append(row)
    return result


def rate(rows, test):
    return sum(map(test, rows)) / len(rows)


late = lambda r: r.timely == "No"
paid = lambda r: r.response == MONEY


def by_rate(rows, field, test, minimum=1):
    found = [(name, len(g), rate(g, test), sum(map(test, g)))
             for name, g in groups(rows, field).items() if len(g) >= minimum]
    return sorted(found, key=lambda x: (-x[2], x[0].casefold()))


def q01(s):
    return [(len(s), len({r.company.casefold() for r in s}), len({r.product for r in s}),
             min(r.received for r in s), max(r.received for r in s))]


def q02(s):
    n = Counter(r.received[:7] for r in s)
    names = {"2026-05": "May", "2026-06": "June", "2026-07": "July"}
    months = sorted(n)
    return [(names[m], n[m], n[m] - n[months[i - 1]] if i else None) for i, m in enumerate(months)]


def q03(s):
    n = Counter(date.fromisoformat(r.received).weekday() for r in s)
    day, last = (date.fromisoformat(f(r.received for r in s)) for f in (min, max))
    days = Counter()
    while day <= last:
        days[day.weekday()] += 1
        day += timedelta(days=1)
    return [(WEEKDAYS[i], n[i], n[i] / days[i]) for i in range(7)]


def q04(s):
    return [(p, n, pct(n, len(s))) for p, n in by_size(Counter(r.product for r in s))]


def q05(s):
    out, running = [], 0
    for name, n in by_size(Counter(r.company for r in s))[:10]:
        running += n
        out.append((name, n, pct(running, len(s))))
    return out


def q06(s):
    out = [(p, *by_size(Counter(r.issue for r in g))[0]) for p, g in groups(s, "product").items()]
    return sorted(out, key=lambda x: (-x[2], x[0]))


def q07(s):
    return [(c, n, k, 100 * share) for c, n, share, k in by_rate(s, "company", late, 30)[:10]]


def q08(s):
    return [(p, n, 100 * share) for p, n, share, _ in by_rate(s, "product", late)]


def q09(s):
    return [(p, n, 100 * share) for p, n, share, _ in by_rate(s, "product", paid)]


def q10(s):
    return [(c, n, 100 * share) for c, n, share, _ in by_rate(s, "company", paid, 50)[:10]]


def q11(s):
    return [(st, n, pct(n, len(s))) for st, n in by_size(Counter(r.state for r in s if r.state))[:10]]


def q12(s):
    states = groups([r for r in s if r.state], "state")
    out = []
    for st, total in by_size(Counter({k: len(v) for k, v in states.items()}))[:10]:
        product, n = by_size(Counter(r.product for r in states[st]))[0]
        out.append((st, product, n, pct(n, total)))
    return out


def q13(s):
    yes = [r for r in s if "Servicemember" in r.tags]
    no = [r for r in s if "Servicemember" not in r.tags]
    a, b = Counter(r.product for r in yes), Counter(r.product for r in no)
    names = sorted({r.product for r in s}, key=lambda p: (-a[p], p))
    return [(p, pct(a[p], len(yes)), pct(b[p], len(no))) for p in names]


def q14(s):
    yes = [r for r in s if "Older American" in r.tags]
    no = [r for r in s if "Older American" not in r.tags]
    a, b = Counter(r.issue for r in yes), Counter(r.issue for r in no)
    return [(i, n, pct(n, len(yes)), pct(b[i], len(no))) for i, n in by_size(a)[:5]]


def q15(s):
    def label(r):
        days = (date.fromisoformat(r.sent) - date.fromisoformat(r.received)).days
        return ("1. same day" if days == 0 else "2. 1 to 7 days" if days <= 7
                else "3. 8 to 30 days" if days <= 30 else "4. more than 30 days")
    return [(k, n, pct(n, len(s))) for k, n in sorted(Counter(map(label, s)).items())]


def q16(s):
    out = [(p, len(g), sum(len(r.text) for r in g) / len(g), max(len(r.text) for r in g))
           for p, g in groups(s, "product").items()]
    return sorted(out, key=lambda x: (-x[2], x[0]))


def q17(s):
    ordered = sorted(s, key=lambda r: (len(r.text), int(r.id)))
    size = len(s) // 4
    assert len(s) % 4 == 0
    parts = [ordered[i * size:(i + 1) * size] for i in range(4)]
    return [(i, len(g[0].text), len(g[-1].text), len(g), 100 * rate(g, paid)) for i, g in enumerate(parts, 1)]


def q18(s):
    may = [r.issue for r in s if r.received[5:7] == "05"]
    june = [r.issue for r in s if r.received[5:7] == "06"]
    a, b = Counter(may), Counter(june)
    out = [(i, pct(a[i], len(may)), pct(b[i], len(june))) for i in {r.issue for r in s}]
    out = sorted(((i, x, y, y - x) for i, x, y in out), key=lambda x: (-round(x[3], 9), x[0].casefold()))
    return out[:10]


def q19(s):
    texts = Counter(r.text for r in s)
    out = [(p, len(g), sum(texts[r.text] > 1 for r in g)) for p, g in groups(s, "product").items()]
    return [(p, n, k, pct(k, n)) for p, n, k in sorted(out, key=lambda x: (-x[2], x[0]))]


def q20(s):
    g = groups(s, "company")
    top = by_size(Counter(r.company for r in s))[:15]
    lateness = {c: rate(g[c], late) for c, _ in top}
    return [(c, n, 100 * lateness[c], 100 * rate(g[c], paid),
             1 + sum(other < lateness[c] for other in lateness.values())) for c, n in top]


EXPECTED = {name: fn for name, fn in list(globals().items()) if re.fullmatch(r"q\d\d", name)}


def same(actual, expected):
    """Text and whole numbers must match exactly. Rounded numbers may differ only by the rounding."""
    if isinstance(actual, Decimal) and isinstance(expected, float):
        places = -actual.as_tuple().exponent
        return abs(float(actual) - expected) <= 0.5 * 10 ** -places + 1e-9
    if isinstance(actual, date):
        return actual.isoformat() == expected
    if isinstance(actual, Decimal):
        return int(actual) == actual == expected
    if isinstance(actual, str):
        return actual.casefold() == expected.casefold()
    return actual == expected


def test_there_are_20_questions_and_each_has_a_check():
    assert len(PATHS) == 20
    assert set(PATHS) == set(EXPECTED)
    for path in PATHS.values():
        assert header(path, "Question").endswith("?")
        assert header(path, "Why")


@pytest.mark.parametrize("number", sorted(EXPECTED))
def test_sql_answer_matches_python(number, db, sample):
    _, actual = answer(db, PATHS[number])
    expected = EXPECTED[number](sample)
    assert len(actual) == len(expected)
    for a, e in zip(actual, expected):
        assert len(a) == len(e) and all(map(same, a, e)), f"SQL says {a} but Python says {e}"
