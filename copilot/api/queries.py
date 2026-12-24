"""The longer SQL questions behind the API, kept apart from the routes."""
import json

from copilot.ai import label_sheet
from copilot.api.database import first, rows
from copilot.rag.draft import SAFE_LINE
from copilot.rag.safety import find_problems
from copilot.rag.search import load_policies

# A complaint can have several AI labels and drafts. n = 1 is the newest one.
NEWEST = """
WITH label AS (
    SELECT complaint_id, topic, urgency, confidence, reason, provider, model,
           ROW_NUMBER() OVER (PARTITION BY complaint_id
                              ORDER BY created_at DESC, provider, prompt_version DESC) AS n
    FROM ai_label
), draft AS (
    SELECT complaint_id, status, ROW_NUMBER() OVER (PARTITION BY complaint_id ORDER BY draft_id DESC) AS n
    FROM reply_draft
)"""
JOINS = """
FROM fact_complaint f
JOIN dim_product p USING (product_key)
JOIN dim_issue i USING (issue_key)
JOIN dim_company c USING (company_key)
JOIN dim_state s USING (state_key)
JOIN dim_date d ON d.date_key = f.received_date_key
LEFT JOIN label l ON l.complaint_id = f.complaint_id AND l.n = 1
LEFT JOIN draft r ON r.complaint_id = f.complaint_id AND r.n = 1"""

STATUS_RULES = {
    "open": "COALESCE(r.status, 'none') <> 'approved'",
    "no_draft": "r.status IS NULL",
    "pending": "r.status = 'pending'",
    "approved": "r.status = 'approved'",
    "rejected": "r.status = 'rejected'",
}


def find_complaints(db, status, topic, urgency, product, text, page, page_size) -> dict:
    """One page of the queue: most urgent first, then newest."""
    # Only fixed words from this file are added to the SQL. Everything a user typed goes in as %s.
    where, params = [STATUS_RULES[status]], []
    for rule, value in (("l.topic = %s", topic), ("l.urgency = %s", urgency), ("p.product = %s", product)):
        if value:
            where.append(rule)
            params.append(value)
    if text:
        safe = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        where.append("f.complaint_id IN (SELECT complaint_id FROM complaint_text WHERE narrative LIKE %s)")
        params.append(f"%{safe}%")
    rules = " WHERE " + " AND ".join(where)
    total = first(db, f"{NEWEST} SELECT COUNT(*) AS total {JOINS}{rules}", params)["total"]
    items = rows(db, f"""{NEWEST}
        SELECT f.complaint_id, d.full_date AS received, p.product, c.company_name AS company,
               l.topic, l.urgency, COALESCE(r.status, 'no_draft') AS status
        {JOINS}{rules}
        ORDER BY FIELD(l.urgency, 'high', 'medium', 'low') = 0, FIELD(l.urgency, 'high', 'medium', 'low'),
                 d.full_date DESC, f.complaint_id DESC
        LIMIT %s OFFSET %s""", [*params, page_size, (page - 1) * page_size])
    for item in items:  # only now read the long texts, because sorting all of them is slow
        item.update(first(db, "SELECT LEFT(narrative, 160) AS start_of_text FROM complaint_text "
                              "WHERE complaint_id = %s", (item["complaint_id"],)))
    return {"total": total, "page": page, "page_size": page_size, "items": items}


def get_drafts(db, complaint_id: int) -> list[dict]:
    drafts = rows(db, "SELECT * FROM reply_draft WHERE complaint_id = %s ORDER BY draft_id DESC", (complaint_id,))
    known = {policy.policy_id: policy for policy in load_policies()}
    for draft in drafts:
        draft["safety_flags"] = json.loads(draft["safety_flags"])
        draft["policies"] = [{"policy_id": key, "title": known[key].title, "text": known[key].text}
                             for key in json.loads(draft.pop("policy_ids")) if key in known]
    return drafts


def get_complaint(db, complaint_id: int) -> dict | None:
    found = first(db, f"""{NEWEST}
        SELECT f.complaint_id, d.full_date AS received, p.product, p.sub_product, i.issue, i.sub_issue,
               c.company_name AS company, s.state, t.narrative, f.is_servicemember, f.is_older_american,
               l.topic, l.urgency, l.confidence, l.reason, l.provider AS label_provider, l.model AS label_model
        {JOINS} JOIN complaint_text t ON t.complaint_id = f.complaint_id
        WHERE f.complaint_id = %s""", (complaint_id,))
    if found:
        found["drafts"] = get_drafts(db, complaint_id)
    return found


def check_edit(text: str) -> list[str]:
    """The same checks as for an AI reply, now as warnings for a person."""
    policies = load_policies()
    return find_problems(text.replace(SAFE_LINE, ""), [policy.policy_id for policy in policies],
                         " ".join(policy.text for policy in policies))


def label_set(db, username: str) -> list[dict]:
    """The one shared list of complaints to label, in its fixed order. The AI is scored on the same list."""
    found = {row["complaint_id"] for row in rows(db, "SELECT complaint_id FROM fact_complaint")}
    mine = {row["complaint_id"]: row for row in rows(
        db, "SELECT complaint_id, topic, urgency FROM human_label WHERE labeled_by = %s", (username,))}
    return [{"complaint_id": number, "my_label": mine.get(number)}
            for number in label_sheet.label_ids() if number in found]


def get_metrics(db) -> dict:
    """Numbers for the manager page."""
    replies = first(db, """
        SELECT COUNT(*) AS drafts,
               COALESCE(SUM(status = 'pending'), 0) AS pending,
               COALESCE(SUM(status = 'approved'), 0) AS approved,
               COALESCE(SUM(status = 'rejected'), 0) AS rejected,
               COALESCE(SUM(status = 'approved' AND BINARY final_text <> BINARY draft_text), 0) AS approved_after_edit,
               COALESCE(SUM(JSON_LENGTH(safety_flags) > 0), 0) AS flagged,
               AVG(TIMESTAMPDIFF(SECOND, created_at, reviewed_at)) / 60 AS average_minutes_to_decide
        FROM reply_draft""")
    decided = replies["approved"] + replies["rejected"]
    replies["approval_rate"] = replies["approved"] / decided if decided else None
    return {
        "replies": replies,
        "complaints": first(db, "SELECT COUNT(*) AS n FROM fact_complaint")["n"],
        "weekly": rows(db, """
            SELECT d.full_date - INTERVAL d.weekday_number - 1 DAY AS week_start, COUNT(*) AS complaints,
                   MIN(d.full_date - INTERVAL d.weekday_number - 1 DAY) >= MIN(ends.first_day)
                   AND MAX(d.full_date - INTERVAL d.weekday_number - 7 DAY) <= MIN(ends.last_day) AS is_full_week
            FROM fact_complaint f JOIN dim_date d ON d.date_key = f.received_date_key
            CROSS JOIN (SELECT MIN(full_date) AS first_day, MAX(full_date) AS last_day
                        FROM fact_complaint JOIN dim_date ON date_key = received_date_key) ends
            GROUP BY week_start ORDER BY week_start"""),
        "topics": rows(db, f"{NEWEST} SELECT topic, COUNT(*) AS complaints FROM label WHERE n = 1 "
                           "GROUP BY topic ORDER BY complaints DESC"),
        "human_labels": first(db, "SELECT COUNT(*) AS n FROM human_label")["n"],
    }
