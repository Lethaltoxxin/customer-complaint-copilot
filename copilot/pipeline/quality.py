"""Quality checks for one day of complaints.

"stop" = the day is not loaded.   "warn" = the day is loaded, but a person should look.
A bad row is set aside in rejected_row with a reason, and the good rows continue,
unless more than MAX_BAD_SHARE of the day is bad. Then the file itself is suspicious.
"""
from dataclasses import dataclass
from datetime import date, timedelta
from statistics import median

from copilot.load import COLUMNS
from copilot.pipeline.archive import NO_DATE, read_date

MAX_BAD_SHARE = 0.05
MAX_DAYS_TO_SEND = 366       # later than this is a typing mistake, and would stretch the calendar
BIGGEST_ID = 4_294_967_295   # the largest number the complaint_id column can hold
LOW, HIGH = 0.5, 2.0         # normal volume: between half and double the usual day
RESPONSES = {
    "Closed", "Closed with explanation", "Closed with monetary relief", "Closed with non-monetary relief",
    "Closed with relief", "Closed without relief", "In progress", "Untimely response",
}
ROW_CHECKS = ("no_blank_ids_or_text", "valid_ids", "unique_ids", "valid_dates", "known_values", "values_fit")


class QualityStop(Exception):
    """A "stop" check failed, so nothing from this day may be loaded."""


@dataclass(frozen=True)
class Check:
    name: str
    severity: str  # "stop" or "warn"
    passed: bool
    detail: str


def find_problem(values: tuple, run_date: date, longest: list[int | None], seen: set[int]):
    """Return (check name, reason) for the first problem in a row, or None for a good row."""
    row = dict(zip(COLUMNS, values))
    complaint_id = row["Complaint ID"]
    if not complaint_id:
        return "no_blank_ids_or_text", "blank complaint ID"
    if not row["Consumer complaint narrative"].strip():
        return "no_blank_ids_or_text", "blank complaint text"
    if not (complaint_id.isascii() and complaint_id.isdigit() and 0 < int(complaint_id) <= BIGGEST_ID):
        return "valid_ids", "complaint ID is not a valid number"
    if int(complaint_id) in seen:
        return "unique_ids", "same complaint ID appears twice"

    received, sent = read_date(row["Date received"]), read_date(row["Date sent to company"])
    if received != run_date:
        return "valid_dates", "received date is not the day being processed"
    if sent is None:
        return "valid_dates", "sent date cannot be read"
    if sent < received:
        return "valid_dates", "sent to the company before it was received"
    if sent > received + timedelta(days=MAX_DAYS_TO_SEND):
        return "valid_dates", "sent to the company more than a year later"

    if row["Timely response?"] not in ("Yes", "No"):
        return "known_values", "timely response is not Yes or No"
    if row["Company response to consumer"] not in RESPONSES:
        return "known_values", "unknown company response"
    for name, value, limit in zip(COLUMNS, values, longest):
        if limit and len(value) > limit:
            return "values_fit", f"{name} is longer than {limit} characters"
    return None


def check_rows(rows: list[tuple], run_date: date, longest: list[int | None]):
    """Split a day into good and bad rows. Returns (good, bad, checks); bad = [(id, reason)]."""
    good, bad, seen = [], [], set()
    failures = dict.fromkeys(ROW_CHECKS, 0)
    for values in rows:
        problem = find_problem(values, run_date, longest, seen)
        if problem:
            check_name, reason = problem
            failures[check_name] += 1
            bad.append((values[0], reason))
        else:
            seen.add(int(values[0]))
            good.append(values)

    checks = [Check(name, "warn", count == 0, f"{count} of {len(rows)} rows failed")
              for name, count in failures.items()]
    share = len(bad) / len(rows) if rows else 0
    checks.append(Check("bad_row_share", "stop", share <= MAX_BAD_SHARE,
                        f"{share:.1%} of the day is bad (limit {MAX_BAD_SHARE:.0%})"))
    return good, bad, checks


def check_volume(counts: dict[str, int], run_date: date) -> Check:
    """Compare with the same weekday in the last 4 weeks, because weekends are always quiet."""
    days = [day for day in counts if day != NO_DATE]
    today = run_date.isoformat()
    if not days or not min(days) <= today <= max(days):
        covers = f"{min(days)} to {max(days)}" if days else "no days"
        return Check("volume", "warn", False, f"{today} is outside the archive, which covers {covers}")

    earlier = [(run_date - timedelta(weeks=weeks)).isoformat() for weeks in (1, 2, 3, 4)]
    usual = [counts.get(day, 0) for day in earlier if day >= min(days)]
    count = counts.get(today, 0)
    if len(usual) < 2:
        return Check("volume", "warn", True, f"{count} complaints; not enough earlier weeks to compare")
    middle = median(usual)
    return Check("volume", "warn", LOW * middle <= count <= HIGH * middle,
                 f"{count} complaints; usual for this weekday: {middle:g}")


def check_no_date(counts: dict[str, int]) -> Check:
    """Complaints without a readable date belong to no day, so say how many there are."""
    count = counts.get(NO_DATE, 0)
    return Check("archive_dates", "warn", count == 0, f"{count} archive complaints have no readable date")
