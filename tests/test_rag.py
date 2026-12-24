"""Policy search and draft replies."""
import json
import re

import pytest

from copilot.ai.taxonomy import TOPICS
from copilot.rag import draft as drafting
from copilot.rag.check_search import FIRST_SET, FRESH_SET, hit_rate, real_hit_rate
from copilot.rag.draft import REVIEW_LINE, SAFE_LINE, draft_reply, write_template
from copilot.rag.safety import find_problems
from copilot.rag.search import POLICY_DIR, PolicyHit, load_policies, search
from test_api_helpers import FRAUD, world  # noqa: F401 (pytest finds the fixture here)


def saved(world, draft_id):
    [(text, ids, provider, model, flags, status)] = world.sql(
        "SELECT draft_text, policy_ids, provider, model, safety_flags, status FROM reply_draft WHERE draft_id = %s",
        (draft_id,))
    return text, json.loads(ids), provider, model, json.loads(flags), status


def use_fake_ai(monkeypatch, answer):
    """Pretend to be the AI. Returns the list of prompts it was given."""
    from copilot.ai import provider
    seen = []

    def fake(connection, purpose, system, user, schema, provider, max_tokens=600):
        seen.append(user)
        if isinstance(answer, Exception):
            raise answer
        return answer
    monkeypatch.setattr(provider, "complete_json", fake)
    return seen


GOOD = {"reply": "Our fraud team looks at the transactions you named (POL-01).", "policy_ids": ["POL-01"]}


# ---------- policies and search ----------

def test_every_policy_says_that_it_is_made_up():
    files = list(POLICY_DIR.glob("*.md"))
    assert len(files) == len(load_policies()) >= 12
    for path in files:
        top = path.read_text(encoding="utf-8").split("##")[0]
        assert "Made up for this demo" in top and "not real policy or legal advice" in top


def test_every_topic_has_a_policy_and_ids_are_unique():
    policies = load_policies()
    assert {topic for policy in policies for topic in policy.topics} == set(TOPICS)
    assert len({policy.policy_id for policy in policies}) == len(policies)


def test_search_finds_the_right_policy_for_most_made_up_questions():
    for questions in (FIRST_SET, FRESH_SET):
        found, with_policy, *_ = hit_rate(questions)
        assert found / with_policy >= 0.9


def test_search_can_say_that_nothing_fits():
    assert search("") == [] and search("asdf qwerty zxcv") == []
    assert search("asdf qwerty zxcv", topic="fraud_or_scam") == []  # a topic alone is not enough


def test_the_topic_helps_but_does_not_decide_alone():
    text = "There is a problem with a payment and a fee"
    ids = {topic: search(text, topic)[0].policy_id for topic in ("fees_or_interest", "payment_or_loan_servicing")}
    assert ids["fees_or_interest"] == "POL-07"
    assert search(FRAUD, topic="application_or_approval")[0].policy_id == "POL-01"


def test_scores_are_sorted_and_limited():
    hits = search("late fee on my loan payment and credit report", top_k=2)
    assert len(hits) == 2 and hits[0].score >= hits[1].score


# ---------- the template ----------

@pytest.mark.parametrize("policy", load_policies(), ids=lambda policy: policy.policy_id)
def test_the_template_passes_its_own_safety_checks(policy):
    hit = PolicyHit(policy.policy_id, policy.title, policy.text, 1.0)
    for topic in (None, *TOPICS):
        text = write_template(topic, [hit])
        assert find_problems(text.replace(SAFE_LINE, ""), [policy.policy_id], policy.text) == []
        assert REVIEW_LINE in text and SAFE_LINE in text and policy.policy_id in text


def test_a_baseline_draft_uses_only_policy_lines(world):
    text, ids, provider, model, flags, status = saved(world, draft_reply(world.db, 1))
    assert (provider, model, flags, status) == ("baseline", "template-v1", [], "pending")
    assert ids[0] == "POL-01" and set(re.findall(r"POL-\d+", text)) == set(ids)
    assert "tricked me" not in text  # words from the complaint are never repeated


def test_a_draft_without_a_policy_is_general_and_flagged(world):
    text, ids, _, _, flags, _ = saved(world, draft_reply(world.db, 5))
    assert ids == [] and flags == ["no_matching_policy"] and "POL-" not in text and REVIEW_LINE in text


def test_unknown_complaint_and_unknown_provider(world):
    with pytest.raises(LookupError):
        draft_reply(world.db, 999)
    with pytest.raises(ValueError):
        draft_reply(world.db, 1, provider="other")


# ---------- the AI, always faked ----------

def test_a_good_ai_reply_is_used_and_gets_the_fixed_lines(world, monkeypatch):
    use_fake_ai(monkeypatch, GOOD)
    text, ids, provider, _, flags, _ = saved(world, draft_reply(world.db, 1, "ollama"))
    assert GOOD["reply"] in text and REVIEW_LINE in text and SAFE_LINE in text
    assert (ids, provider, flags) == (["POL-01"], "ollama", [])


def test_no_budget_or_no_ai_falls_back_to_the_template(world, monkeypatch):
    from copilot.ai.provider import BudgetError
    use_fake_ai(monkeypatch, BudgetError("no budget"))
    _, _, provider, _, flags, _ = saved(world, draft_reply(world.db, 1, "claude"))
    assert (provider, flags) == ("baseline", ["ai_not_available_template_used"])


def test_the_marker_around_the_complaint_is_new_each_time(world, monkeypatch):
    seen = use_fake_ai(monkeypatch, GOOD)
    draft_reply(world.db, 1, "ollama")
    draft_reply(world.db, 1, "ollama")
    markers = [set(re.findall(r"COMPLAINT-[0-9a-f]{16}", prompt)) for prompt in seen]
    assert len(markers[0]) == len(markers[1]) == 1 and markers[0] != markers[1]


@pytest.mark.parametrize("answer", [
    {}, {"reply": "", "policy_ids": ["POL-01"]}, {"reply": None, "policy_ids": []},
    {"reply": "Hello", "policy_ids": "POL-01"}, {"reply": "No policy named.", "policy_ids": []},
    {"reply": "See POL-99.", "policy_ids": ["POL-99"]}, {"reply": "See POL-01 and POL-99.", "policy_ids": ["POL-01"]},
    {"reply": "Not named in the text.", "policy_ids": ["POL-01"]},
    {"reply": "POL-01 " + "a" * 3000, "policy_ids": ["POL-01"]},
], ids=str)
def test_a_badly_shaped_ai_reply_is_refused(world, monkeypatch, answer):
    use_fake_ai(monkeypatch, answer)
    text, _, provider, _, flags, _ = saved(world, draft_reply(world.db, 1, "ollama"))
    assert provider == "baseline" and "ai_reply_refused_template_used" in flags and "POL-99" not in text


def test_an_error_while_saving_is_not_hidden(world, monkeypatch):
    monkeypatch.setattr(drafting, "TEMPLATE_MODEL", "x" * 200)  # too long for the column
    with pytest.raises(Exception):
        draft_reply(world.db, 1)
    world.db.rollback()


def test_real_hit_rate_counts_only_policies_about_the_right_topic():
    from copilot.ai.data import Complaint
    text = "They keep adding overdraft fees and interest charges"
    right, wrong = Complaint(1, text, "fees_or_interest"), Complaint(2, text, "application_or_approval")
    assert real_hit_rate([right, wrong], ["fees_or_interest"] * 2, top_k=1) == 0.5
