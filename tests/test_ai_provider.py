"""The door to the AI models: money, answers, logging. No real AI model is ever called here."""
import json
from decimal import Decimal
from types import SimpleNamespace

import anthropic
import httpx
import httpx2
import pytest
from test_edge_cases import TEST_DATABASE

from copilot.ai import provider
from copilot.ai.provider import BudgetError, ProviderError, complete_json
from copilot.config import connect
from copilot.migrate import migrate

SCHEMA = {"type": "object", "properties": {"color": {"type": "string", "enum": ["red", "blue"]}},
          "required": ["color"], "additionalProperties": False}
GOOD, BAD = '{"color": "red"}', '{"color": "secret text"}'


@pytest.fixture
def connection():
    connection = connect(TEST_DATABASE)
    migrate(connection)
    connection.cursor().execute("DELETE FROM ai_call")
    connection.commit()
    yield connection
    connection.close()


@pytest.fixture(autouse=True)
def safe_settings(monkeypatch):
    """Fake key, no waiting, and a stop if a test forgets to fake a model."""
    def forgot(*args, **kwargs):
        raise AssertionError("a test tried to call a real AI model")
    for name in ("CLAUDE_MODEL", "OLLAMA_MODEL", "OLLAMA_URL", "OLLAMA_CONTEXT", "USD_TO_INR"):
        monkeypatch.setenv(name, "")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "fake-key")
    monkeypatch.setenv("AI_BUDGET_INR", "100")
    monkeypatch.setattr(provider, "WAIT_SECONDS", 0)
    monkeypatch.setattr(provider, "make_claude_client", forgot)
    monkeypatch.setattr(provider.httpx, "post", forgot)


def fake_claude(monkeypatch, *replies):
    """Each reply is text, a stop_reason like 'refusal', or an error to raise."""
    asked, left = [], list(replies)

    def create(**request):
        asked.append(request)
        reply = left.pop(0)
        if isinstance(reply, Exception):
            raise reply
        stop, text = ("end_turn", reply) if reply.startswith("{") or reply == "not json" else (reply, "")
        blocks = [SimpleNamespace(type="thinking", thinking=""), SimpleNamespace(type="text", text=text)]
        return SimpleNamespace(content=blocks, stop_reason=stop, usage=SimpleNamespace(input_tokens=1000, output_tokens=200))

    client = SimpleNamespace(messages=SimpleNamespace(create=create))
    monkeypatch.setattr(provider, "make_claude_client", lambda: client)
    return asked


def ask(connection, name="claude"):
    return complete_json(connection, "label", "system", "user", SCHEMA, name)


def log(connection):
    cursor = connection.cursor()
    cursor.execute("SELECT ok, cost_inr, input_tokens, output_tokens, error_text FROM ai_call ORDER BY call_id")
    return cursor.fetchall()


def test_good_answer_is_returned_and_logged_with_its_cost(connection, monkeypatch):
    asked = fake_claude(monkeypatch, GOOD)
    assert ask(connection) == {"color": "red"}
    # By hand: (1000 x $0.10 + 200 x $0.50) / 1,000,000 = $0.0002, x 100 = 0.02 INR
    assert log(connection) == [(1, Decimal("0.020000"), 1000, 200, None)]
    assert asked[0]["model"] == "claude-haiku-5-5"
    assert asked[0]["output_config"]["format"]["schema"]["additionalProperties"] is False
    assert not {"temperature", "top_p", "top_k"} & set(asked[0])   # this model refuses them


def test_request_and_reply_fit_the_real_anthropic_library(connection, monkeypatch):
    """The real library, but the network is faked, so nothing leaves this computer."""
    sent = []

    def answer(request):
        sent.append(json.loads(request.content))
        return httpx2.Response(200, json={
            "id": "msg_1", "type": "message", "role": "assistant", "model": "claude-haiku-5-5",
            "content": [{"type": "text", "text": GOOD}], "stop_reason": "end_turn", "stop_sequence": None,
            "usage": {"input_tokens": 1000, "output_tokens": 200}})

    network = anthropic.DefaultHttpxClient(transport=httpx2.MockTransport(answer))
    client = anthropic.Anthropic(api_key="fake-key", http_client=network, max_retries=0)
    monkeypatch.setattr(provider, "make_claude_client", lambda: client)
    assert ask(connection) == {"color": "red"}
    assert sent[0]["max_tokens"] == 1600 and sent[0]["output_config"]["effort"] == "low"
    assert log(connection)[0][1] == Decimal("0.020000")


@pytest.mark.parametrize("name, value, error", [
    ("ANTHROPIC_API_KEY", "", ProviderError), ("AI_BUDGET_INR", "", BudgetError), ("AI_BUDGET_INR", "0", BudgetError),
    ("AI_BUDGET_INR", "-5", BudgetError), ("AI_BUDGET_INR", "nan", BudgetError), ("AI_BUDGET_INR", "lots", BudgetError),
    ("CLAUDE_MODEL", "claude-unknown", ProviderError), ("USD_TO_INR", "0", BudgetError)])
def test_claude_is_off_without_correct_settings(connection, monkeypatch, name, value, error):
    asked = fake_claude(monkeypatch, GOOD)
    monkeypatch.setenv(name, value)
    with pytest.raises(error):
        ask(connection)
    assert asked == [] and log(connection) == []


@pytest.mark.parametrize("extra, allowed", [("0", True), ("-0.000001", False)])
def test_budget_boundary(connection, monkeypatch, extra, allowed):
    """Reaching the budget exactly is allowed. One millionth of a rupee over is not."""
    asked = fake_claude(monkeypatch, GOOD)
    spent = Decimal("3.5")
    connection.cursor().execute(
        "INSERT INTO ai_call (purpose, provider, model, cost_inr, ok) VALUES ('reply', 'claude', 'x', %s, 1)", (spent,))
    worst = provider.worst_case_inr("claude-haiku-5-5", "system", "user", SCHEMA, 600)
    monkeypatch.setenv("AI_BUDGET_INR", str(spent + worst + Decimal(extra)))
    if allowed:
        assert ask(connection) == {"color": "red"}
    else:
        with pytest.raises(BudgetError):
            ask(connection)
    assert len(asked) == allowed


def test_worst_case_by_hand():
    # Input: 6 + 4 letters + the schema + 2000 extra. Output: 600 + 1000 for thinking.
    most_input = 10 + len(json.dumps(SCHEMA)) + 2000
    dollars = (most_input * Decimal("0.10") + 1600 * Decimal("0.50")) / 1_000_000
    assert abs(provider.worst_case_inr("claude-haiku-5-5", "system", "user", SCHEMA, 600) - dollars * 100) < Decimal("0.000002")


def test_every_retry_must_also_fit_the_budget(connection, monkeypatch):
    asked = fake_claude(monkeypatch, BAD, GOOD)
    worst = provider.worst_case_inr("claude-haiku-5-5", "system", "user", SCHEMA, 600)
    monkeypatch.setenv("AI_BUDGET_INR", str(worst + Decimal("0.01")))   # the first try costs 0.02
    with pytest.raises(BudgetError):
        ask(connection)
    assert len(asked) == 1


def test_a_call_that_is_still_running_already_counts(connection, monkeypatch):
    """Two programs at once cannot both spend the last rupee."""
    worst = provider.worst_case_inr("claude-haiku-5-5", "system", "user", SCHEMA, 600)
    monkeypatch.setenv("AI_BUDGET_INR", str(worst))
    provider.start_call(connection, "label", "claude", "claude-haiku-5-5", worst)
    other = connect(TEST_DATABASE)
    with pytest.raises(BudgetError):
        provider.start_call(other, "label", "claude", "claude-haiku-5-5", worst)
    other.close()


@pytest.mark.parametrize("bad", [BAD, "not json", "{}", '{"color": "red", "extra": 1}', "max_tokens"])
def test_wrong_answers_are_refused_after_three_tries(connection, monkeypatch, bad):
    asked = fake_claude(monkeypatch, bad, bad, bad, GOOD)
    with pytest.raises(ProviderError):
        ask(connection)
    rows = log(connection)
    assert len(asked) == len(rows) == 3
    assert all(ok == 0 and cost == Decimal("0.02") for ok, cost, *_ in rows)   # wrong answers cost money too
    assert "secret text" not in str(rows)                                       # the log never repeats the answer


def test_second_try_can_work(connection, monkeypatch):
    fake_claude(monkeypatch, BAD, GOOD)
    assert ask(connection) == {"color": "red"}
    assert [row[0] for row in log(connection)] == [0, 1]


REQUEST = httpx2.Request("POST", "https://example.test")


def status_error(code):
    return anthropic.APIStatusError("private detail", response=httpx2.Response(code, request=REQUEST), body=None)


@pytest.mark.parametrize("problem, tries, costs_money", [
    (status_error(401), 1, False), (status_error(400), 1, False), (status_error(429), 3, False),
    (status_error(500), 3, False), (anthropic.APITimeoutError(request=REQUEST), 3, True)])
def test_errors(connection, monkeypatch, problem, tries, costs_money):
    asked = fake_claude(monkeypatch, *[problem] * 3)
    with pytest.raises(ProviderError):
        ask(connection)
    rows = log(connection)
    assert len(asked) == len(rows) == tries
    # After a timeout we cannot know if we paid, so the worst case is counted.
    assert all((row[1] > 0) == costs_money for row in rows)
    assert "private detail" not in str(rows)


def test_refusal_is_not_tried_again(connection, monkeypatch):
    asked = fake_claude(monkeypatch, "refusal", GOOD)
    with pytest.raises(ProviderError):
        ask(connection)
    assert len(asked) == 1


def test_very_long_prompt_is_refused_because_it_has_a_higher_price(connection, monkeypatch):
    asked = fake_claude(monkeypatch, GOOD)
    with pytest.raises(ProviderError):
        complete_json(connection, "label", "s", "x" * 100_000, SCHEMA, "claude")
    assert asked == []


def fake_ollama(monkeypatch, content, status=200, **extra):
    asked = []

    def post(url, json, timeout):
        asked.append((url, json))
        return httpx.Response(status, json={"message": {"content": content}, "prompt_eval_count": 50,
                                            "eval_count": 5, "done_reason": "stop", **extra})
    monkeypatch.setattr(provider.httpx, "post", post)
    return asked


def test_ollama_is_free_and_gets_the_schema(connection, monkeypatch):
    monkeypatch.setenv("AI_BUDGET_INR", "")   # needs no budget
    asked = fake_ollama(monkeypatch, GOOD)
    assert ask(connection, "ollama") == {"color": "red"}
    assert asked[0][0] == "http://127.0.0.1:11434/api/chat" and asked[0][1]["format"] == SCHEMA
    assert asked[0][1]["model"] == "qwen2.5:7b"
    assert log(connection) == [(1, Decimal(0), 50, 5, None)]


def test_ollama_bad_answers_cut_answers_and_missing_model(connection, monkeypatch):
    for options, tries in (({"content": BAD}, 3), ({"content": GOOD, "done_reason": "length"}, 3),
                           ({"content": GOOD, "status": 404}, 1)):
        asked = fake_ollama(monkeypatch, **options)
        with pytest.raises(ProviderError):
            ask(connection, "ollama")
        assert len(asked) == tries


def test_ollama_not_running_gives_a_clear_message(connection, monkeypatch):
    def post(*args, **kwargs):
        raise httpx.ConnectError("no")
    monkeypatch.setattr(provider.httpx, "post", post)
    with pytest.raises(ProviderError, match="not running"):
        ask(connection, "ollama")
    assert len(log(connection)) == 1


def test_baseline_is_not_a_chat_model(connection):
    with pytest.raises(ProviderError):
        ask(connection, "baseline")
