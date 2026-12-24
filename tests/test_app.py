"""The Streamlit pages, run without a browser against the real API code and the test database."""
import sys

import httpx
import pytest
from streamlit.testing.v1 import AppTest

from copilot.config import ROOT
from test_api_helpers import EVIL_HTML, PASSWORD, new_draft, world  # noqa: F401

APP = ROOT / "app"
sys.path.insert(0, str(APP))  # Streamlit does this by itself when the app runs
import client  # noqa: E402


@pytest.fixture(autouse=True)
def app_uses_the_test_api(world, monkeypatch):
    monkeypatch.setattr(client, "http", world.client)


def open_page(world, page, who="agent", **state):
    test = AppTest.from_file(str(APP / page), default_timeout=20)
    test.session_state["token"] = world.heads[who]["Authorization"].removeprefix("Bearer ")
    test.session_state["username"] = who
    test.session_state["role"] = "manager" if who == "boss" else "agent"
    for key, value in state.items():
        test.session_state[key] = value
    test.run()
    assert not test.exception, test.exception
    return test


def words(test) -> str:
    """Everything on the page that is plain text or a message."""
    parts = [*test.text, *test.markdown, *test.caption, *test.info, *test.warning, *test.error, *test.success]
    return "\n".join(str(part.value) for part in parts)


def button(test, label):
    return next(item for item in test.button if item.label == label)


def test_login_wrong_then_right_then_log_out(world):
    test = AppTest.from_file(str(APP / "Home.py"), default_timeout=20).run()
    test.text_input[0].input("agent")
    test.text_input[1].input("wrong password")
    button(test, "Log in").click().run()
    assert "Wrong username or password" in test.error[0].value and "token" not in test.session_state
    test.text_input[0].input("agent")
    test.text_input[1].input(PASSWORD)
    button(test, "Log in").click().run()
    assert not test.exception and test.title[0].value == "Review queue"
    assert "Logged in as agent (agent)" in words(test)
    button(test, "Log out").click().run()
    assert "token" not in test.session_state and button(test, "Log in")


def test_an_old_login_goes_back_to_the_login_page(world):
    test = AppTest.from_file(str(APP / "Home.py"), default_timeout=20)
    test.session_state["token"], test.session_state["username"], test.session_state["role"] = "old", "agent", "agent"
    test.run()
    assert not test.exception and button(test, "Log in")
    assert "Please log in again" in test.info[0].value


def test_queue_lists_filters_and_has_an_empty_state(world):
    test = open_page(world, "screens/queue.py")
    assert "6 complaints" in words(test) and "Fraud or scam" in words(test)
    test.text_input[0].input("overdraft").run()
    assert "2 complaints" in words(test)
    test.text_input[0].input("no such words").run()
    assert "No complaints match" in test.info[0].value


def test_complaint_page_without_a_choice(world):
    test = open_page(world, "screens/complaint.py")
    assert "Open a complaint from the review queue" in test.info[0].value


def test_make_edit_and_approve(world):
    world.sql("DELETE FROM reply_draft WHERE complaint_id = 1")
    test = open_page(world, "screens/complaint.py", complaint_id=1)
    assert "nothing is sent" in words(test)
    button(test, "Make a draft").click().run()
    assert "POL-01" in test.text_area[0].value
    # A risky edit first gives a warning and saves nothing.
    test.text_area[0].input("We will refund you.")
    button(test, "Approve and save").click().run()
    assert "It may promise money" in words(test)
    assert world.sql("SELECT status FROM reply_draft WHERE complaint_id = 1") == [("pending",)]
    test.checkbox[0].check()
    button(test, "Approve and save").click().run()
    assert world.sql("SELECT status, final_text FROM reply_draft WHERE complaint_id = 1") == [
        ("approved", "We will refund you.")]
    assert "Approved by agent" in words(test)


def test_reject_needs_a_reason_and_then_offers_a_new_draft(world):
    new_draft(world, 3)
    test = open_page(world, "screens/complaint.py", complaint_id=3)
    button(test, "Reject").click().run()
    assert "write a short reason" in test.error[0].value
    test.text_area[1].input("Too vague")
    button(test, "Reject").click().run()
    assert "Reason: Too vague" in words(test) and button(test, "Make a draft")


def test_a_draft_decided_by_someone_else_gives_a_clear_message(world):
    draft_id = new_draft(world, 4)
    test = open_page(world, "screens/complaint.py", complaint_id=4)
    world.client.post(f"/drafts/{draft_id}/reject", json={"note": "mine"}, headers=world.heads["agent2"])
    button(test, "Approve and save").click().run()
    assert "Someone has already decided" in test.error[0].value


def test_html_and_links_from_strangers_are_shown_as_plain_text(world):
    draft_id = new_draft(world, 2)
    world.sql("UPDATE reply_draft SET status = 'rejected', draft_text = %s, review_note = %s, reviewed_by = 'agent', "
              "reviewed_at = NOW() WHERE draft_id = %s", (EVIL_HTML, EVIL_HTML, draft_id))
    test = open_page(world, "screens/complaint.py", complaint_id=2)
    assert EVIL_HTML in [item.value for item in test.text]
    risky = [*test.markdown, *test.caption, *test.info, *test.warning, *test.error, *test.success]
    assert not any("evil.example" in str(item.value) for item in risky)
    queue = open_page(world, "screens/queue.py")
    assert not any("evil.example" in str(item.value) for item in [*queue.markdown, *queue.caption])


def test_no_page_turns_html_on():
    for path in APP.rglob("*.py"):
        code = path.read_text(encoding="utf-8")
        assert "unsafe_allow_html" not in code and "st.html" not in code and "components" not in code
        assert "mysql" not in code.lower().replace("never opens mysql", "") and "copilot." not in code


def test_an_attack_is_explained_to_the_person(world):
    new_draft(world, 6)
    test = open_page(world, "screens/complaint.py", complaint_id=6)
    assert "give orders to the AI" in test.warning[0].value


def test_labeling_saves_and_goes_on(world):
    test = open_page(world, "screens/labeling.py")
    assert "Complaint 1 of 6" in [item.value for item in test.subheader]
    button(test, "Save and go on").click().run()
    assert "choose a topic and an urgency" in test.error[0].value
    test.radio[0].set_value("other")
    test.radio[1].set_value("low")
    button(test, "Save and go on").click().run()
    assert not test.exception and "Complaint 2 of 6" in [item.value for item in test.subheader]
    button(test, "Previous").click().run()
    assert test.radio[0].value == "other"  # your earlier choice is shown, so you can change it


def test_manager_page_has_numbers_and_an_agent_gets_a_refusal(world):
    test = open_page(world, "screens/manager.py", who="boss")
    assert "Approval rate" in [item.label for item in test.metric]
    assert "No sudden rise was found" in words(test)
    test = open_page(world, "screens/manager.py", who="agent")
    assert "Only managers can see this" in test.error[0].value and not test.metric


def test_when_the_api_is_down_the_page_says_so(world, monkeypatch):
    def down(*_, **__):
        raise httpx.ConnectError("refused")
    monkeypatch.setattr(client.http, "request", down)
    test = open_page(world, "screens/queue.py")
    assert "cannot reach its API" in test.error[0].value and button(test, "Try again")
