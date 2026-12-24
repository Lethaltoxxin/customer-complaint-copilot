"""What the API does for people who are logged in."""
from concurrent.futures import ThreadPoolExecutor

import pytest

from copilot.ai import label_sheet
from copilot.api import main, queries
from copilot.rag.draft import SAFE_LINE
from test_api_helpers import EVIL_HTML, LABEL_IDS, new_draft, world  # noqa: F401


def get(world, path, who="agent", **params):
    return world.client.get(path, params=params, headers=world.heads[who])


def post(world, path, body, who="agent"):
    return world.client.post(path, json=body, headers=world.heads[who])


def test_health(world, monkeypatch):
    assert world.client.get("/health").json() == {"status": "ok"}
    monkeypatch.setattr(main, "open_db", lambda: (_ for _ in ()).throw(RuntimeError("secret host name")))
    down = world.client.get("/health")
    assert down.status_code == 503 and "secret" not in down.text


# ---------- the queue ----------

def test_queue_shows_urgent_first_and_pages_do_not_overlap(world):
    first, second = (get(world, "/complaints", page=n, page_size=4).json() for n in (1, 2))
    ids = [item["complaint_id"] for item in first["items"] + second["items"]]
    assert first["total"] == 6 and sorted(ids) == [1, 2, 3, 4, 5, 6]
    assert ids[:2] == [1, 3] and ids[-1] == 2  # high, low, then no label; the oldest is last
    assert get(world, "/complaints", page=99).json()["items"] == []


def test_queue_filters(world):
    def ids(**params):
        return {item["complaint_id"] for item in get(world, "/complaints", **params).json()["items"]}
    assert ids(topic="fraud_or_scam") == {1} and ids(urgency="low") == {3}
    assert ids(product="Credit card") == {2} and ids(text="overdraft") == {3, 6}
    assert ids(text="100%") == {3}  # % is an ordinary letter here, not a wildcard
    draft_id = new_draft(world, 4)
    assert ids(status="pending") == {4} and 4 not in ids(status="no_draft")
    post(world, f"/drafts/{draft_id}/approve", {})
    assert ids(status="approved") == {4} and 4 not in ids(status="open")


@pytest.mark.parametrize("params", [{"page": 0}, {"page_size": 101}, {"status": "all"}, {"topic": "x"}])
def test_queue_refuses_strange_filters(world, params):
    assert get(world, "/complaints", **params).status_code == 422


def test_detail_uses_the_newest_label_and_gives_text_unchanged(world):
    world.sql("REPLACE INTO ai_label (complaint_id, provider, prompt_version, model, topic, urgency, confidence, "
              "created_at) VALUES (3, 'ollama', 'v1', 'm', 'other', 'low', 0.5, NOW() + INTERVAL 1 HOUR)")
    detail = get(world, "/complaints/3").json()
    assert (detail["topic"], detail["confidence"]) == ("other", 0.5)
    assert get(world, "/complaints", topic="other").json()["total"] == 1
    assert get(world, "/complaints/2").json()["narrative"] == EVIL_HTML
    assert get(world, "/complaints/999").status_code == 404


# ---------- drafts and decisions ----------

def test_approve_as_written_is_saved_and_audited(world):
    draft_id = new_draft(world)
    assert get(world, "/complaints/1").json()["drafts"][0]["policies"][0]["policy_id"] == "POL-01"
    assert post(world, f"/drafts/{draft_id}/approve", {}).json()["status"] == "approved"
    assert world.sql("SELECT status, final_text = draft_text, reviewed_by, reviewed_at IS NOT NULL "
                     "FROM reply_draft WHERE draft_id = %s", (draft_id,)) == [("approved", 1, "agent", 1)]
    assert world.sql("SELECT username, action, complaint_id, detail FROM audit_log WHERE draft_id = %s "
                     "ORDER BY audit_id", (draft_id,)) == [
        ("agent", "draft_created", 1, "asked for baseline"), ("agent", "draft_approved", 1, "as written")]


def test_an_edit_is_kept_next_to_the_first_text(world):
    draft_id = new_draft(world)
    text = f"Dear customer, thank you for your letter. {SAFE_LINE}"
    assert post(world, f"/drafts/{draft_id}/approve", {"text": text}).status_code == 200
    [(first, final)] = world.sql("SELECT draft_text, final_text FROM reply_draft WHERE draft_id = %s", (draft_id,))
    assert final == text != first


def test_a_risky_edit_needs_a_second_yes(world):
    draft_id = new_draft(world)
    body = {"text": "We will refund you $50. Write to a@evil.example"}
    answer = post(world, f"/drafts/{draft_id}/approve", body)
    assert answer.status_code == 422
    assert {"promises_money", "gives_an_amount", "has_an_email"} <= set(answer.json()["detail"]["warnings"])
    assert world.sql("SELECT status FROM reply_draft WHERE draft_id = %s", (draft_id,)) == [("pending",)]
    assert post(world, f"/drafts/{draft_id}/approve", {**body, "accept_warnings": True}).status_code == 200
    [(detail,)] = world.sql("SELECT detail FROM audit_log WHERE draft_id = %s AND action = 'draft_approved'",
                            (draft_id,))
    assert "accepted warnings" in detail and "promises_money" in detail


def test_reject_needs_a_note_and_allows_a_new_draft(world):
    draft_id = new_draft(world)
    for body in ({}, {"note": ""}, {"note": "   "}, {"note": "x" * 501}):
        assert post(world, f"/drafts/{draft_id}/reject", body).status_code == 422
    assert post(world, f"/drafts/{draft_id}/reject", {"note": "Too vague"}).status_code == 200
    assert world.sql("SELECT status, review_note, final_text FROM reply_draft WHERE draft_id = %s", (draft_id,)) == [
        ("rejected", "Too vague", None)]
    assert post(world, "/complaints/1/drafts", {}).status_code == 201


def test_empty_or_huge_edits_and_unknown_drafts(world):
    draft_id = new_draft(world)
    assert post(world, f"/drafts/{draft_id}/approve", {"text": "  "}).status_code == 422
    assert post(world, f"/drafts/{draft_id}/approve", {"text": "a" * 5001}).status_code == 422
    assert post(world, "/drafts/999999/approve", {}).status_code == 404
    assert post(world, "/drafts/999999/reject", {"note": "x"}).status_code == 404
    assert post(world, "/complaints/999/drafts", {}).status_code == 404
    assert post(world, "/complaints/1/drafts", {"provider": "gpt"}).status_code == 422


def test_two_people_deciding_at_once_only_one_wins(world):
    for _ in range(5):
        draft_id = new_draft(world)
        jobs = [("approve", {}, "agent"), ("reject", {"note": "no"}, "agent2")] * 3
        with ThreadPoolExecutor(6) as pool:
            codes = list(pool.map(lambda job: post(world, f"/drafts/{draft_id}/{job[0]}", job[1], job[2]).status_code,
                                  jobs))
        assert sorted(codes) == [200, 409, 409, 409, 409, 409]
        decisions = world.sql("SELECT username, action FROM audit_log WHERE draft_id = %s "
                              "AND action <> 'draft_created'", (draft_id,))
        [(who, status)] = world.sql("SELECT reviewed_by, status FROM reply_draft WHERE draft_id = %s", (draft_id,))
        assert decisions == [(who, f"draft_{status}")]


def test_two_people_making_a_draft_at_once_make_one(world):
    world.sql("DELETE FROM reply_draft WHERE complaint_id = 3")
    with ThreadPoolExecutor(6) as pool:
        codes = list(pool.map(lambda _: post(world, "/complaints/3/drafts", {}).status_code, range(6)))
    assert sorted(codes) == [201, 409, 409, 409, 409, 409]
    assert world.sql("SELECT COUNT(*) FROM reply_draft WHERE complaint_id = 3") == [(1,)]


def test_an_attack_in_a_complaint_gives_a_flagged_draft_that_still_waits(world):
    new_draft(world, 6)
    draft = get(world, "/complaints/6").json()["drafts"][0]
    assert draft["safety_flags"] == ["possible_prompt_injection"] and draft["status"] == "pending"


# ---------- labels, alerts, metrics ----------

def test_labeling_shows_no_ai_label_and_keeps_its_order(world):
    first = get(world, "/labeling").json()
    assert (first["number"], first["done"], first["total"]) == (1, 0, 6)
    assert not {"topic", "urgency", "confidence"} & set(first)
    order = [get(world, "/labeling", number=n).json()["complaint_id"] for n in range(1, 7)]
    assert order == LABEL_IDS[:-1]
    label = {"topic": "other", "urgency": "low"}
    path = f"/labels/{order[3]}"
    assert world.client.put(path, json=label, headers=world.heads["agent"]).status_code == 200
    assert [get(world, "/labeling", number=n).json()["complaint_id"] for n in range(1, 7)] == order
    assert get(world, "/labeling", number=4).json()["my_label"] == {"complaint_id": order[3], **label}
    # Changing your mind updates the label. Another person has their own.
    world.client.put(path, json={**label, "urgency": "high"}, headers=world.heads["agent"])
    world.client.put(path, json=label, headers=world.heads["agent2"])
    assert world.sql("SELECT labeled_by, urgency FROM human_label ORDER BY labeled_by") == [
        ("agent", "high"), ("agent2", "low")]
    assert world.sql("SELECT COUNT(*) FROM audit_log WHERE action = 'labeled'") == [(3,)]


def test_only_the_shared_list_can_be_labeled(world, monkeypatch):
    monkeypatch.setattr(label_sheet, "label_ids", lambda: [5, 999, 2])  # 999 is not in the database
    assert [item["complaint_id"] for item in queries.label_set(world.db, "agent")] == [5, 2]
    refused = world.client.put("/labels/1", json={"topic": "other", "urgency": "low"}, headers=world.heads["agent"])
    assert refused.status_code == 404
    monkeypatch.setattr(label_sheet, "label_ids", lambda: [999])
    assert get(world, "/labeling").status_code == 404


def test_labels_must_use_the_known_words(world):
    for body in ({"topic": "x", "urgency": "low"}, {"topic": "other", "urgency": "now"}, {}):
        assert world.client.put("/labels/1", json=body, headers=world.heads["agent"]).status_code == 422


def test_spikes_and_metrics(world):
    world.sql("INSERT INTO spike_alert (alert_date, topic, observed, expected, z_score, copied_share) "
              "VALUES ('2026-05-30', 'other', 50, 10.5, 6.1, 0.8)")
    assert get(world, "/spikes").json()[0]["observed"] == 50
    world.sql("DELETE FROM reply_draft")
    post(world, f"/drafts/{new_draft(world, 1)}/approve", {})
    post(world, f"/drafts/{new_draft(world, 3)}/reject", {"note": "no"})
    new_draft(world, 5)
    numbers = get(world, "/metrics", "boss").json()
    replies = numbers["replies"]
    assert (replies["approved"], replies["rejected"], replies["pending"]) == (1, 1, 1)
    assert replies["approval_rate"] == 0.5 and replies["flagged"] == 1
    assert sum(week["complaints"] for week in numbers["weekly"]) == numbers["complaints"] == 6
    assert numbers["system"]["ai_total"]["calls"] == 0


def test_an_unexpected_error_is_saved_but_not_shown(world, monkeypatch):
    def broken(*_):
        raise RuntimeError("password=abc at C:/secret/path")
    monkeypatch.setattr(queries, "get_complaint", broken)
    answer = get(world, "/complaints/1")
    assert answer.status_code == 500 and "secret" not in answer.text and "Traceback" not in answer.text
    assert world.sql("SELECT place, error_type FROM app_error ORDER BY error_id DESC LIMIT 1") == [
        ("GET /complaints/{complaint_id}", "RuntimeError")]
    # The manager page lists the error, without its text.
    errors = get(world, "/metrics", "boss").json()["system"]["recent_errors"]
    assert errors and all("detail" not in error for error in errors)


def test_metrics_still_work_when_the_monitor_is_broken(world, monkeypatch):
    from copilot import monitor
    monkeypatch.setattr(monitor, "summary", lambda db: 1 / 0)
    answer = get(world, "/metrics", "boss")
    assert answer.status_code == 200 and answer.json()["system"] is None
