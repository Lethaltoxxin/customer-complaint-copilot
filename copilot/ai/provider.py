"""One door to every AI chat model: it asks, checks the answer, counts the cost and logs the call.

ollama = free, runs on this computer.
claude = paid. It stays off unless ANTHROPIC_API_KEY and AI_BUDGET_INR are both set.

Good to know: complete_json saves its log at once with connection.commit(), so call it
before you start writing your own rows, not in the middle.
"""
import json
import os
import time
from decimal import ROUND_UP, Decimal, InvalidOperation

import httpx
import jsonschema

ATTEMPTS = 3              # one try and two more
WAIT_SECONDS = 1          # wait 1 second, then 2, between tries
CLAUDE_TIMEOUT = 60
OLLAMA_TIMEOUT = 300      # a model on a normal laptop can be slow

# US dollars for 1 million tokens (input, output). Checked on 2026-12-25 at
# https://platform.claude.com/docs/en/about-claude/pricing
# Haiku has this price only for prompts up to 100,000 tokens, so longer prompts are refused.
CLAUDE_PRICES = {
    "claude-haiku-5-5": (Decimal("0.10"), Decimal("0.50")),
    "claude-sonnet-5-6": (Decimal("2"), Decimal("10")),
}
DEFAULT_CLAUDE_MODEL = "claude-haiku-5-5"
MAX_PROMPT_TOKENS = 100_000
EXTRA_INPUT_TOKENS = 2_000     # Claude adds its own hidden text about the JSON format
THINKING_TOKENS = 1_000        # Claude may think before it answers, and that is billed as output
DEFAULT_USD_TO_INR = "100"     # a careful guess, not a live rate. Set USD_TO_INR to change it


class ProviderError(Exception):
    """The AI model gave no usable answer."""


class BudgetError(ProviderError):
    """The call was stopped before it was made, because it could pass the budget."""


class TryAgain(ProviderError):
    """A problem that may go away on the next try."""

    def __init__(self, message, cost_unknown=False):
        super().__init__(message)
        self.cost_unknown = cost_unknown


def model_name(provider) -> str:
    """Which model a provider uses now."""
    if provider == "ollama":
        return os.getenv("OLLAMA_MODEL") or "qwen2.5:7b"
    if provider == "claude":
        return os.getenv("CLAUDE_MODEL") or DEFAULT_CLAUDE_MODEL
    raise ProviderError(f"'{provider}' is not an AI chat model. Use ollama or claude.")


def complete_json(connection, purpose, system, user, schema, provider, max_tokens=600) -> dict:
    """Ask an AI model and return its answer as a dict that fits the schema."""
    model = model_name(provider)
    ask = ask_claude if provider == "claude" else ask_ollama
    if provider == "claude":
        check_claude_is_on(model)

    for attempt in range(1, ATTEMPTS + 1):
        worst_cost = worst_case_inr(model, system, user, schema, max_tokens) if provider == "claude" else Decimal(0)
        call_id = start_call(connection, purpose, provider, model, worst_cost)
        started = time.monotonic()
        used = {"input": 0, "output": 0}   # ask() fills this in, also when the answer is bad
        try:
            answer = read_answer(ask(model, system, user, schema, max_tokens, used), schema)
        except Exception as error:
            problem = str(error) if isinstance(error, ProviderError) else type(error).__name__
            unknown = getattr(error, "cost_unknown", not isinstance(error, ProviderError))
            # If we cannot know what a failed call cost, count the worst case.
            cost = worst_cost if unknown else cost_inr(model, used)
            finish_call(connection, call_id, used, cost, started, problem)
            if isinstance(error, TryAgain) and attempt < ATTEMPTS:
                time.sleep(WAIT_SECONDS * attempt)
                continue
            if isinstance(error, ProviderError):
                raise
            raise ProviderError(f"{provider} failed: {problem}") from error
        finish_call(connection, call_id, used, cost_inr(model, used), started, None)
        return answer


def read_answer(text, schema) -> dict:
    """Turn the answer into a dict. Refuse it if it does not fit the schema."""
    try:
        answer = json.loads(text)
        jsonschema.validate(answer, schema)
    except ValueError:
        raise TryAgain("the answer was not valid JSON") from None
    except jsonschema.ValidationError as error:
        # Say which field and which rule, never the value: it may repeat a private complaint.
        raise TryAgain(f"the answer broke the rule '{error.validator}' at {error.json_path}") from None
    if not isinstance(answer, dict):
        raise TryAgain("the answer was not a JSON object")
    return answer


# ---------- Ollama (free) ----------

def ask_ollama(model, system, user, schema, max_tokens, used) -> str:
    url = (os.getenv("OLLAMA_URL") or "http://127.0.0.1:11434").rstrip("/")
    context = int(os.getenv("OLLAMA_CONTEXT") or 8192)
    # Ollama silently cuts a prompt that is too long, so stop here instead. 3 letters = 1 token, roughly.
    if (len(system) + len(user)) / 3 + max_tokens > context:
        raise ProviderError("the prompt is too long for the local model")
    body = {
        "model": model,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        "format": schema,
        "stream": False,
        "options": {"temperature": 0, "seed": 42, "num_predict": max_tokens, "num_ctx": context},
    }
    try:
        response = httpx.post(f"{url}/api/chat", json=body, timeout=OLLAMA_TIMEOUT)
    except httpx.ConnectError:
        raise ProviderError("Ollama is not running. Start the Ollama app and try again.") from None
    except httpx.TransportError as error:
        raise TryAgain(f"Ollama did not answer: {type(error).__name__}") from None
    if response.status_code >= 500:
        raise TryAgain(f"Ollama error {response.status_code}")
    if response.status_code != 200:
        raise ProviderError(f"Ollama error {response.status_code}. Is the model '{model}' downloaded?")
    reply = response.json()
    used["input"], used["output"] = reply.get("prompt_eval_count", 0), reply.get("eval_count", 0)
    if reply.get("done_reason") == "length":
        raise TryAgain("the answer was cut off (max_tokens is too small)")
    return reply["message"]["content"]


# ---------- Claude (paid) ----------

def make_claude_client():
    import anthropic
    # max_retries=0: every try must pass the budget check and be logged, so we retry ourselves.
    return anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"], timeout=CLAUDE_TIMEOUT, max_retries=0)


def ask_claude(model, system, user, schema, max_tokens, used) -> str:
    import anthropic
    try:
        reply = make_claude_client().messages.create(
            model=model,
            max_tokens=max_tokens + THINKING_TOKENS,
            system=system,
            messages=[{"role": "user", "content": user}],
            output_config={
                "effort": "low",
                "format": {"type": "json_schema", "schema": anthropic.transform_schema(schema)},
            },
        )
    except anthropic.APIStatusError as error:       # Claude answered with an error: not billed
        kind = TryAgain if error.status_code in (408, 409, 429) or error.status_code >= 500 else ProviderError
        raise kind(f"Claude error {error.status_code}") from None
    except anthropic.APIConnectionError as error:   # no answer, for example a timeout: maybe billed
        raise TryAgain(f"Claude did not answer: {type(error).__name__}", cost_unknown=True) from None
    used["input"], used["output"] = reply.usage.input_tokens, reply.usage.output_tokens
    if reply.stop_reason == "refusal":
        raise ProviderError("Claude refused to answer")
    if reply.stop_reason != "end_turn":
        raise TryAgain(f"Claude stopped early: {reply.stop_reason}")
    texts = [block.text for block in reply.content if block.type == "text"]
    if not texts:
        raise TryAgain("Claude sent no text")
    return texts[-1]


# ---------- Money ----------

def check_claude_is_on(model) -> None:
    if not os.getenv("ANTHROPIC_API_KEY"):
        raise ProviderError("Claude is off: ANTHROPIC_API_KEY is not set.")
    budget_inr()
    if model not in CLAUDE_PRICES:
        raise ProviderError(f"No price is known for '{model}'. Choose one of: {', '.join(CLAUDE_PRICES)}")


def read_amount(name, default=None) -> Decimal:
    try:
        amount = Decimal(os.getenv(name) or default or "")
    except InvalidOperation:
        raise BudgetError(f"Claude is off: {name} is not set to a number.") from None
    if not amount.is_finite() or amount <= 0:
        raise BudgetError(f"Claude is off: {name} must be more than 0.")
    return amount


def budget_inr() -> Decimal:
    """The most that may ever be spent in total (not per day or per month)."""
    return read_amount("AI_BUDGET_INR")


def cost_inr(model, used) -> Decimal:
    if model not in CLAUDE_PRICES:
        return Decimal(0)   # local models are free
    price_in, price_out = CLAUDE_PRICES[model]
    dollars = (used["input"] * price_in + used["output"] * price_out) / 1_000_000
    rupees = dollars * read_amount("USD_TO_INR", DEFAULT_USD_TO_INR)
    return rupees.quantize(Decimal("0.000001"), rounding=ROUND_UP)


def worst_case_inr(model, system, user, schema, max_tokens) -> Decimal:
    """The most one call can cost. A token is at least one byte, so bytes can only guess too high."""
    text = system + user + json.dumps(schema)
    most_input = len(text.encode("utf-8")) + EXTRA_INPUT_TOKENS
    if most_input > MAX_PROMPT_TOKENS:
        raise ProviderError("the prompt is too long: above this size Claude costs more")
    return cost_inr(model, {"input": most_input, "output": max_tokens + THINKING_TOKENS})


# ---------- The log: one row in ai_call for every try ----------

def start_call(connection, purpose, provider, model, worst_cost) -> int:
    """Check the budget and write the log row before the call.

    The row starts with the worst-case cost. So if this program crashes, or two programs
    run at the same time, the money is already counted.
    """
    connection.commit()   # start fresh, so we see what other programs have spent
    cursor = connection.cursor(buffered=True)
    lock = f"ai_budget_{connection.database}"[:64]
    if provider == "claude":
        cursor.execute("SELECT GET_LOCK(%s, 10)", (lock,))   # one program at a time
        if cursor.fetchone()[0] != 1:
            raise ProviderError("another program is busy with the budget check, try again")
    try:
        if provider == "claude":
            cursor.execute("SELECT COALESCE(SUM(cost_inr), 0) FROM ai_call")
            spent, budget = cursor.fetchone()[0], budget_inr()
            if spent + worst_cost > budget:   # exactly reaching the budget is allowed
                raise BudgetError(f"Stopped before calling Claude: spent {spent} INR, this call could cost "
                                  f"{worst_cost} INR, the budget is {budget} INR.")
        cursor.execute(
            "INSERT INTO ai_call (purpose, provider, model, cost_inr, ok, error_text) VALUES (%s, %s, %s, %s, 0, %s)",
            (purpose, provider, model, worst_cost, "started, no result yet"))
        connection.commit()
        return cursor.lastrowid
    finally:
        if provider == "claude":
            cursor.execute("SELECT RELEASE_LOCK(%s)", (lock,))
            cursor.fetchone()


def finish_call(connection, call_id, used, cost, started, problem) -> None:
    connection.cursor().execute(
        "UPDATE ai_call SET input_tokens = %s, output_tokens = %s, cost_inr = %s, latency_ms = %s, "
        "ok = %s, error_text = %s WHERE call_id = %s",
        (used["input"], used["output"], cost, int((time.monotonic() - started) * 1000),
         problem is None, problem and problem[:500], call_id))
    connection.commit()
