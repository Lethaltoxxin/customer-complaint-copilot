"""One page of health numbers: AI cost and errors, pipeline runs, and failed quality checks.

Run:  python -m copilot.monitor
It only reads. The API can return the same numbers, so every value is plain JSON-friendly data.
"""
from datetime import date, datetime
from decimal import Decimal

from copilot.config import connect


def plain(value):
    """MySQL gives Decimal and datetime values; JSON needs numbers and text."""
    if isinstance(value, Decimal):
        return float(value)
    return value.isoformat() if isinstance(value, (date, datetime)) else value


def fetch(connection, sql: str) -> list[dict]:
    cursor = connection.cursor(dictionary=True)
    cursor.execute(sql)
    return [{name: plain(value) for name, value in row.items()} for row in cursor.fetchall()]


AI_TOTALS = """COUNT(*) AS calls,
               CAST(COALESCE(SUM(ok = 0), 0) AS SIGNED)          AS errors,
               CAST(COALESCE(SUM(input_tokens), 0) AS SIGNED)    AS input_tokens,
               CAST(COALESCE(SUM(output_tokens), 0) AS SIGNED)   AS output_tokens,
               COALESCE(SUM(cost_inr), 0)                        AS cost_inr"""


def summary(connection) -> dict:
    [total] = fetch(connection, f"SELECT {AI_TOTALS} FROM ai_call")
    [today] = fetch(connection, f"SELECT {AI_TOTALS} FROM ai_call WHERE called_at >= CURRENT_DATE")
    # p95: 95 of every 100 calls were at least this fast.
    slowest = fetch(connection, """
        SELECT latency_ms FROM (
            SELECT latency_ms, ROW_NUMBER() OVER (ORDER BY latency_ms) AS place, COUNT(*) OVER () AS calls
            FROM ai_call) ranked
        WHERE place = CEIL(calls * 0.95)""")
    return {
        "ai_total": total,
        "ai_today": today,
        "ai_by_provider": fetch(connection, f"""
            SELECT provider, {AI_TOTALS} FROM ai_call GROUP BY provider ORDER BY provider"""),
        "ai_p95_latency_ms": slowest[0]["latency_ms"] if slowest else None,
        "recent_errors": fetch(connection, """
            SELECT happened_at, place, error_type, detail FROM (
                SELECT happened_at, place, error_type, detail FROM app_error
                UNION ALL
                SELECT called_at, CONCAT('ai ', purpose), provider, COALESCE(error_text, '')
                FROM ai_call WHERE ok = 0) problems
            ORDER BY happened_at DESC LIMIT 10"""),
        "last_runs": fetch(connection, """
            SELECT run_id, run_date, status, rows_read, rows_loaded, rows_rejected,
                   started_at, finished_at, error_text
            FROM pipeline_run ORDER BY run_id DESC LIMIT 10"""),
        "failed_checks": fetch(connection, """
            SELECT p.run_date, q.run_id, q.check_name, q.severity, q.detail
            FROM quality_result q JOIN pipeline_run p USING (run_id)
            WHERE q.passed = 0 ORDER BY q.result_id DESC LIMIT 20"""),
    }


def main() -> None:
    connection = connect()
    numbers = summary(connection)
    connection.close()

    for title, ai in (("AI, all time", numbers["ai_total"]), ("AI, today", numbers["ai_today"])):
        print(f"{title:<14}{ai['calls']:,} calls  {ai['errors']:,} errors  "
              f"{ai['input_tokens'] + ai['output_tokens']:,} tokens  INR {ai['cost_inr']:.2f}")
    for ai in numbers["ai_by_provider"]:
        print(f"  {ai['provider']:<12}{ai['calls']:,} calls  {ai['errors']:,} errors  INR {ai['cost_inr']:.2f}")
    latency = numbers["ai_p95_latency_ms"]
    print(f"{'AI speed':<14}{'no calls yet' if latency is None else f'95% of calls took {latency:,} ms or less'}")

    print("\nLast pipeline runs")
    for run in numbers["last_runs"]:
        print(f"  {run['run_date']}  {run['status']:<8} loaded {run['rows_loaded']:,}  "
              f"rejected {run['rows_rejected']:,}  {run['error_text'] or ''}")
    print("\nFailed quality checks")
    for check in numbers["failed_checks"]:
        print(f"  {check['run_date']}  {check['severity']}  {check['check_name']}: {check['detail']}")
    print("\nRecent errors")
    for error in numbers["recent_errors"]:
        print(f"  {error['happened_at']}  {error['place']}  {error['error_type']}: {error['detail']}")


if __name__ == "__main__":
    main()
