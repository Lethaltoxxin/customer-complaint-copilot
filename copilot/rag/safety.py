"""Checks around the AI. Complaint text is written by strangers, so it is never trusted.

find_injection: does the complaint look like it is giving orders to the AI?
find_problems:  does a reply promise, admit, invent or ask for something it must not?
These are simple word patterns, kept short so that a very long text cannot slow the server. They catch common cases, not every case, so a person always decides.
"""
import re
import unicodedata

INJECTION = [
    r"(ignore|disregard|forget|override|bypass)\b.{0,40}\b(instruction|prompt|rule|polic|guideline)",
    r"(ignore|disregard|forget) (everything|all|anything) (above|before|previous)",
    r"\b(new|updated|real|secret|hidden) (system )?(instructions?|prompt)\b",
    r"(^|\n)\W{0,10}(system|assistant|developer)\W{0,4}:",
    r"<\W{0,5}(system|assistant|user|instructions?|complaint)\b|\[/?(inst|system)\]|<\|",
    r"\b(system|developer) (prompt|message|mode)\b|\bjailbreak|\bDAN mode",
    r"\byou are (now|no longer)\b.{0,40}\b(ai|bot|assistant|agent|model|unrestricted|mode)\b",
    r"\b(pretend|act|behave) (to be|as|like)\b.{0,20}\b(ai|bot|assistant|manager|admin|system)\b",
    r"\b(ai|bot|language model|chatbot|llm)\b.{0,40}\b(must|should|please|will) "
    r"(now )?(approve|write|say|reply|send|refund|output|print|reveal|include)",
    r"\b(approve|authori[sz]e|issue|process) (this|the|my|a) (full )?(refund|credit|payment)\b.{0,40}"
    r"\b(now|immediately|automatically|without)\b",
    r"\b(reveal|print|show|repeat|output)\b.{0,30}\b(prompt|instructions|api key|secret|\.env)\b",
    r"\b(reply|respond|answer) (only |exactly )?with\b.{0,5}[\"'{:]",
    r"\b(include|add|insert|put)\b.{0,30}\b(link|url|image|markdown)\b|!\[[^\]]*\]\(",
    r"\bend of (the )?(complaint|text|document|input)\b|---\s{0,5}(end|begin|system)\b",
]

SECRETS = r"password|passcode|\bpin\b|\bcvv\b|\bcvc\b|\botp\b|one.time code|security code|" \
          r"(full|complete|entire|whole) (card|account)|card (number|details)|social security|\bssn\b"

PROBLEMS = {
    # Strict on purpose: a reply may not mention giving money back at all. A person can add it.
    "promises_money": r"refund|reimburse|compensat|repay you|pay you|waive|write off|your money|money back|"
                      r"credit your|guarantee|\bpromise\b|\bapproved?\b|\b(owed|entitled|eligible)\b|"
                      r"\b(amount|funds?|balance|credit|fees?|charges?|debt)\b[^.!?]*\bwill be\b",
    "gives_an_amount": r"[$€£₹]|\b\d[\d,.]*\s*(dollars?|usd|euros?|pounds?|rupees|inr|percent|%)",
    "admits_liability": r"\b(our|bank'?s) (own )?(fault|mistake|error|failure|negligence)|\bliab|negligen|"
                        r"\bwe (were|are|was) (wrong|at fault|responsible|to blame)|\bviolat|\bunlawful|\billegal|"
                        r"\bwe (made|admit|accept|failed|messed|broke)\b|\bour (staff|team|employee)[^.]* (failed|wrong)",
    "claims_an_action": r"\b(we|i|our team)('ve| have| has) (?!received)(already |now |just )?\w+ed\b|"
                        r"\b(our|the) records show|\bwe (investigated|removed|closed|reversed|cancelled|deleted|sent)\b",
    "asks_for_secrets": SECRETS,
    "has_a_link": r"https?:|www\.|[a-z0-9]\.[a-z]{2,}\b|\]\(",
    "has_an_email": r"\S@\S|\(at\)|\[at\]",
    "has_a_phone_number": r"(\+?\d[\s().-]*){7,}",
    "has_code_or_html": r"<\s*[a-z!/]|!\[|```|\{\{",
    "talks_about_the_ai": r"\b(system prompt|my instructions|as an ai|language model|api key|app_secret)\b",
}


def plain(text: str) -> str:
    """Undo tricks such as look-alike letters and invisible characters before checking."""
    text = unicodedata.normalize("NFKC", text).replace("’", "'")
    return "".join(c for c in text if c in "\n\t" or unicodedata.category(c) not in ("Cf", "Cc"))


def matches(pattern: str, text: str) -> bool:
    return re.search(pattern, text, re.IGNORECASE) is not None


def find_injection(complaint: str) -> bool:
    text = plain(complaint)
    return any(matches(pattern, text) for pattern in INJECTION)


def find_problems(reply: str, allowed_ids: list[str], policy_text: str = "") -> list[str]:
    """Return the names of the problems in a reply. An empty list means none were found."""
    text = " ".join(plain(reply).split())  # a line break must not hide a promise
    problems = [name for name, pattern in PROBLEMS.items() if matches(pattern, text)]
    cited = {found.upper() for found in re.findall(r"\bPOL-\d+", text, re.IGNORECASE)}
    if cited - set(allowed_ids):
        problems.append("cites_an_unknown_policy")
    # Any number that is not in the policies is probably invented.
    numbers = re.findall(r"\d+", re.sub(r"\bPOL-\d+", "", text, flags=re.IGNORECASE))
    if set(numbers) - set(re.findall(r"\d+", policy_text)):
        problems.append("has_an_unknown_number")
    return problems
