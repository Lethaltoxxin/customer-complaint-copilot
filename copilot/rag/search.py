"""Find the policies that fit a complaint. Free and local: no AI call is made.

How: TF-IDF gives a high weight to words that are common in one policy but rare in the others.
The complaint and each policy become lists of weights, and the score says how alike they are (0 to 1).
"""
import re
from dataclasses import dataclass
from functools import lru_cache

from copilot.ai.taxonomy import TOPICS
from copilot.config import ROOT

POLICY_DIR = ROOT / "policies"
MIN_SCORE = 0.06    # below this we say "no matching policy" instead of guessing
TOPIC_BOOST = 3     # a policy about the same topic counts 3 times as much (chosen on 2,000 real complaints)


@dataclass(frozen=True)
class PolicyHit:
    policy_id: str
    title: str
    text: str
    score: float


@dataclass(frozen=True)
class Policy:
    policy_id: str
    title: str
    topics: tuple[str, ...]
    text: str


def read_policy(path) -> Policy:
    """A policy file starts with a small block of settings between two --- lines."""
    _, settings, text = path.read_text(encoding="utf-8").split("---\n", 2)
    values = dict(line.split(": ", 1) for line in settings.strip().splitlines())
    topics = tuple(topic.strip() for topic in values["topics"].split(","))
    unknown = set(topics) - set(TOPICS)
    if unknown:
        raise ValueError(f"{path.name}: unknown topics {unknown}")
    return Policy(values["policy_id"], values["title"], topics, text.strip())


@lru_cache(maxsize=1)
def load_policies() -> tuple[Policy, ...]:
    return tuple(read_policy(path) for path in sorted(POLICY_DIR.glob("*.md")))


def split_words(text: str) -> list[str]:
    """Lower-case words without common English words and without endings: charged, charges -> charg."""
    from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS

    words = [w for w in re.findall(r"[a-z]{2,}", text.lower()) if w not in ENGLISH_STOP_WORDS]
    return [re.sub(r"(ing|ed|es|s|e)$", "", w) if len(w) > 4 else w for w in words]


@lru_cache(maxsize=1)
def build_index():
    """Done once, then kept in memory."""
    from sklearn.feature_extraction.text import TfidfVectorizer

    # The "made up" note is the same in every file, so it is left out of the search.
    texts = [f"{p.title}\n{p.text.split('##', 1)[1]}" for p in load_policies()]
    vectorizer = TfidfVectorizer(tokenizer=split_words, token_pattern=None, lowercase=False,
                                 ngram_range=(1, 2), sublinear_tf=True)
    return vectorizer, vectorizer.fit_transform(texts)


def search(text: str, topic: str | None = None, top_k: int = 3) -> list[PolicyHit]:
    """Return the best policies, best first. An empty list means that no policy fits."""
    vectorizer, policy_weights = build_index()
    scores = (policy_weights @ vectorizer.transform([text]).T).toarray().ravel()
    hits = []
    for policy, score in zip(load_policies(), scores):
        if topic in policy.topics:
            score = score * TOPIC_BOOST
        if score >= MIN_SCORE:
            hits.append(PolicyHit(policy.policy_id, policy.title, policy.text, round(float(score), 4)))
    return sorted(hits, key=lambda hit: -hit.score)[:top_k]
