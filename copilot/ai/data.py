"""Read complaints from the original files and split them: 20,000 for testing, the rest for training."""
import hashlib
import re
from collections import namedtuple
from concurrent.futures import ProcessPoolExecutor

from copilot.ai.taxonomy import silver_topic
from copilot.config import RANDOM_SEED, RAW_DIR, SAMPLE_SIZE
from copilot.download import FILES
from copilot.load import pick_sample, read_rows_with_text

Complaint = namedtuple("Complaint", "id text topic")   # topic = the silver topic


def make_complaint(row) -> Complaint:
    return Complaint(int(row[0]), row[6], silver_topic(row[2], row[4], row[5]))


def text_key(text: str) -> str:
    """A fingerprint that ignores numbers, XXXX blanks, punctuation and capital letters.

    Copied letters often differ only in a name or a date, so this finds more copies
    than comparing the exact text.
    """
    words = re.sub(r"x{2,}|[^a-z]+", " ", text.lower()).split()
    return hashlib.sha256(" ".join(words).encode()).hexdigest()


def split(rows, size=SAMPLE_SIZE, seed=RANDOM_SEED) -> tuple[list[Complaint], list[Complaint]]:
    """Return (test, train). No complaint and no copied text is in both, so the test is fair."""
    test = [make_complaint(row) for row in pick_sample(rows, size, seed)]
    test_ids = {item.id for item in test}
    test_texts = {text_key(item.text) for item in test}
    train = [make_complaint(row) for row in rows if int(row[0]) not in test_ids]
    return test, [item for item in train if text_key(item.text) not in test_texts]


def read_all_rows() -> list[tuple]:
    with ProcessPoolExecutor(max_workers=len(FILES)) as pool:
        parts = pool.map(read_rows_with_text, [RAW_DIR / name for name in FILES])
        return [row for part in parts for row in part]
