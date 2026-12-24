"""Train the free topic model and save it in models/.

Run:  python -m copilot.ai.train      (needs the downloaded files, takes 2 to 3 minutes)

It learns only from archive complaints outside the 20,000 sample, and never from a
copy of a sample text. It learns from SILVER labels (see taxonomy.py), and it reads
only the text: the product and issue boxes would give the silver answer away.
"""
import hashlib
import json
import platform
from collections import Counter
from datetime import date

import joblib
import sklearn
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline

from copilot.ai.data import read_all_rows, split
from copilot.config import RANDOM_SEED, ROOT

MODEL_FILE = ROOT / "models" / "topic_model.joblib"
INFO_FILE = ROOT / "models" / "topic_model.json"


def build_model():
    """These settings were the best on a held-back part of the TRAINING rows, not on the 20,000 sample."""
    return make_pipeline(
        # Turn each text into numbers: how special each word (or pair of words) is for this text.
        TfidfVectorizer(ngram_range=(1, 2), max_features=40_000, min_df=3, sublinear_tf=True,
                        strip_accents="unicode", token_pattern=r"(?u)\b[a-zA-Z][a-zA-Z']+\b"),
        # "balanced" = small topics count as much as big ones.
        LogisticRegression(C=1, class_weight="balanced", max_iter=300, random_state=RANDOM_SEED),
    )


def file_checksum(path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save_model(model, train) -> dict:
    MODEL_FILE.parent.mkdir(exist_ok=True)
    joblib.dump(model, MODEL_FILE, compress=3)
    info = {
        "what": "TF-IDF + logistic regression, complaint text to topic",
        "trained_on": date.today().isoformat(),
        "labels": "silver (rules on the consumer's form answers), not human labels",
        "training_complaints": len(train),
        "per_topic": dict(Counter(item.topic for item in train).most_common()),
        "seed": RANDOM_SEED,
        "versions": {"python": platform.python_version(), "scikit-learn": sklearn.__version__,
                     "joblib": joblib.__version__},
        "sha256": file_checksum(MODEL_FILE),
    }
    INFO_FILE.write_text(json.dumps(info, indent=2) + "\n", encoding="utf-8")
    return info


def load_model():
    """Return (model, model name). A joblib file can run code when opened, so check it first."""
    if not MODEL_FILE.exists() or not INFO_FILE.exists():
        raise SystemExit("The topic model is missing. Run: python -m copilot.ai.train")
    info = json.loads(INFO_FILE.read_text(encoding="utf-8"))
    if file_checksum(MODEL_FILE) != info["sha256"]:
        raise SystemExit("The topic model file was changed or damaged. Run: python -m copilot.ai.train")
    return joblib.load(MODEL_FILE), f"tfidf-logreg-{info['sha256'][:8]}"


def main() -> None:
    _, train = split(read_all_rows())
    print(f"training on {len(train):,} complaints")
    model = build_model().fit([item.text for item in train], [item.topic for item in train])
    save_model(model, train)
    print(f"saved {MODEL_FILE.relative_to(ROOT)} ({MODEL_FILE.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
