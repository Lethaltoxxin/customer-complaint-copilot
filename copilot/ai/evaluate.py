"""Measure how good the labels are and write results/EVALS.md.

Run:  python -m copilot.ai.evaluate
      python -m copilot.ai.evaluate --ollama 40    first ask the AI model on this computer about 40 complaints

SILVER = compared with rules on the consumer's form answers.  GOLD = compared with a person's labels.
"""
import argparse
import random
from collections import Counter
from datetime import date

from sklearn.metrics import accuracy_score, precision_recall_fscore_support

from copilot.ai.data import make_complaint, text_key
from copilot.ai.label import LOW_CONFIDENCE, VERSIONS, label_rows
from copilot.ai.label_sheet import SHEET_SIZE, label_ids
from copilot.ai.taxonomy import TOPICS, URGENCIES
from copilot.ai.train import load_model
from copilot.ai.urgency import find_urgency
from copilot.config import RANDOM_SEED, RESULTS_DIR, connect
from copilot.load import read_sample

REPORT = RESULTS_DIR / "EVALS.md"


# ---------- The numbers ----------

def score(truth, guesses, names) -> dict:
    """precision = when we say X, how often it is X. recall = of all real X, how many we found. F1 = both in one."""
    names = [name for name in names if name in set(truth) | set(guesses)]
    precision, recall, f1, support = precision_recall_fscore_support(
        truth, guesses, labels=names, zero_division=0)
    return {
        "rows": [(name, float(p), float(r), float(f), int(s))
                 for name, p, r, f, s in zip(names, precision, recall, f1, support)],
        "macro": tuple(float(values.mean()) for values in (precision, recall, f1)),
        "accuracy": float(accuracy_score(truth, guesses)),
        "count": len(truth),
    }


def confusions(truth, guesses, top=10) -> list[tuple]:
    """The most common mistakes: (true topic, our guess, how many, share of that true topic)."""
    sizes = Counter(truth)
    wrong = Counter((t, g) for t, g in zip(truth, guesses) if t != g)
    return [(t, g, n, n / sizes[t]) for (t, g), n in sorted(wrong.items(), key=lambda kv: (-kv[1], kv[0]))[:top]]


# ---------- Reading labels from MySQL ----------

def read_gold(connection) -> dict:
    """Human labels for the 200 chosen complaints only (label_ids). If two people labelled one, the newest counts.

    Other human labels (corrections made in the app) are left out: people correct
    the hard or wrong cases, so they would make the score look worse than it is.
    """
    ids, cursor = set(label_ids()), connection.cursor()
    cursor.execute("SELECT complaint_id, topic, urgency FROM human_label ORDER BY labeled_at, labeled_by")
    return {i: (topic, urgency) for i, topic, urgency in cursor.fetchall() if i in ids}


def read_ollama(connection, ids) -> dict:
    cursor = connection.cursor()
    cursor.execute("SELECT complaint_id, topic, model FROM ai_label WHERE provider = 'ollama' AND prompt_version = %s",
                   (VERSIONS["ollama"],))
    return {i: (topic, model) for i, topic, model in cursor.fetchall() if i in ids}


def ollama_sample(complaints, size) -> list:
    """A fixed random sample. The first 30 are the same whether you ask for 30 or 50."""
    shuffled = sorted(complaints, key=lambda item: item.id)
    random.Random(RANDOM_SEED).shuffle(shuffled)
    return shuffled[:size]


# ---------- The report ----------

def score_table(result) -> str:
    lines = ["| Label | Precision | Recall | F1 | Complaints |", "|---|---:|---:|---:|---:|"]
    lines += [f"| {n} | {p:.3f} | {r:.3f} | {f:.3f} | {s:,} |" for n, p, r, f, s in result["rows"]]
    p, r, f = result["macro"]
    lines.append(f"| **Average of all labels (macro)** | {p:.3f} | {r:.3f} | **{f:.3f}** | {result['count']:,} |")
    return "\n".join(lines) + f"\n\nRight overall (accuracy): **{result['accuracy']:.1%}**"


def gold_section(gold, topic_guess, urgency_guess) -> str:
    if len(gold) < SHEET_SIZE:
        return (f"Not available: {len(gold)} of {SHEET_SIZE} labelled.\n\n"
                "This part fills itself in when a person has labelled the sheet "
                "(`python -m copilot.ai.label_sheet`). Until then nobody can say how good the topics really are, "
                "and **no accuracy is known for urgency at all**.")
    ids = sorted(gold)
    parts = ["The sheet has the same number of complaints for each silver topic, so the overall number here is "
             "for a balanced sheet, not for a normal day."]
    for title, place, guess, names in (("Topic", 0, topic_guess, TOPICS), ("Urgency", 1, urgency_guess, URGENCIES)):
        result = score([gold[i][place] for i in ids], [guess[i] for i in ids], names)
        parts.append(f"### {title}\n\n{score_table(result)}")
    return "\n\n".join(parts)


def ollama_section(silver, topic_guess, ollama, note) -> str:
    if not ollama:
        return f"Not measured. {note}"
    ids = sorted(ollama)
    truth = [silver[i] for i in ids]
    small = score(truth, [topic_guess[i] for i in ids], TOPICS)
    large = score(truth, [ollama[i][0] for i in ids], TOPICS)
    models = ", ".join(sorted({model for _, model in ollama.values()}))
    return (f"The same {len(ids)} complaints for both. This is a very small sample: one complaint is "
            f"{1 / len(ids):.1%}, so small differences mean nothing.\n\n"
            "| Model | Accuracy | Macro F1 |\n|---|---:|---:|\n"
            f"| Free topic model (baseline) | {small['accuracy']:.1%} | {small['macro'][2]:.3f} |\n"
            f"| {models} | {large['accuracy']:.1%} | {large['macro'][2]:.3f} |")


def write_report(complaints, guesses, chances, model_name, gold, ollama, ollama_note="") -> str:
    silver = [item.topic for item in complaints]
    result = score(silver, guesses, TOPICS)
    biggest = Counter(silver).most_common(1)[0][0]
    simple = score(silver, [biggest] * len(silver), TOPICS)
    simple_f1 = sum(row[3] for row in simple["rows"]) / len(simple["rows"])

    keys = [text_key(item.text) for item in complaints]
    first_seen = {key: place for place, key in reversed(list(enumerate(keys)))}
    unique = sorted(first_seen.values())
    no_copies = score([silver[i] for i in unique], [guesses[i] for i in unique], TOPICS)

    sure = [i for i, chance in enumerate(chances) if chance >= LOW_CONFIDENCE]
    unsure = [i for i, chance in enumerate(chances) if chance < LOW_CONFIDENCE]
    right = lambda places: sum(silver[i] == guesses[i] for i in places) / max(len(places), 1)

    topic_guess = {item.id: guess for item, guess in zip(complaints, guesses)}
    wanted = set(gold)
    urgency_guess = {item.id: find_urgency(item.text)[0] for item in complaints if item.id in wanted}
    mistakes = "\n".join(f"| {t} | {g} | {n:,} | {share:.0%} |" for t, g, n, share in confusions(silver, guesses))

    return f"""# How good are the AI labels?

Made by `python -m copilot.ai.evaluate` on {date.today().isoformat()}. Do not edit by hand.
Model: `{model_name}` (TF-IDF + logistic regression, free, runs on this computer).

**In one line:** the topic model agrees with the silver label on **{result['accuracy']:.1%}** of {len(silver):,}
complaints it never saw (macro F1 **{result['macro'][2]:.3f}**). Always guessing the biggest topic gives
{simple['accuracy']:.1%} (macro F1 {simple_f1:.3f}).

## What it is compared with

**Silver labels** come from rules on what the consumer picked on the CFPB form
([taxonomy.py](../copilot/ai/taxonomy.py)). They are **not** human labels and not the truth. People pick
wrong boxes, and many complaints fit two topics. So this measures agreement with the form, not real correctness.

The model learned only from other archive complaints. Copies of the texts below, also copies that differ only
in numbers, blanks or punctuation, were removed from the training data.

## Topic, against silver labels

{score_table(result)}

| Compare | Accuracy | Macro F1 |
|---|---:|---:|
| Topic model | {result['accuracy']:.1%} | {result['macro'][2]:.3f} |
| Topic model, each copied text counted once ({len(unique):,} complaints) | {no_copies['accuracy']:.1%} | {no_copies['macro'][2]:.3f} |
| Always guess "{biggest}" | {simple['accuracy']:.1%} | {simple_f1:.3f} |

### Biggest mix-ups

| Silver topic | Model said | How many | Share of that silver topic |
|---|---|---:|---:|
{mistakes}

### Does "confidence" mean anything?

| Group | Complaints | Agrees with silver |
|---|---:|---:|
| Confidence {LOW_CONFIDENCE} or more | {len(sure):,} ({len(sure) / len(silver):.0%}) | {right(sure):.1%} |
| Below {LOW_CONFIDENCE}: a person should check | {len(unsure):,} ({len(unsure) / len(silver):.0%}) | {right(unsure):.1%} |

## GOLD: against labels made by a person

{gold_section(gold, topic_guess, urgency_guess)}

## AI model on this computer (Ollama)

{ollama_section(dict(zip(topic_guess, silver)), topic_guess, ollama, ollama_note)}

## Honest limits

- Silver labels are partly wrong, so a perfect model could not reach 100% here. How wrong is unknown until the gold sheet is filled in.
- Urgency comes from written word rules. It has not been measured. Do not quote any accuracy for it.
- The training and test complaints are from the same three months. Newer complaints may score lower.
- Complaints added later by the pipeline may have been in the training data. They are not part of this test.
- The Claude option was tested only with a fake client. No paid call was made, so its quality is unknown.
- English, US complaints with text only. Nothing here says how it works in other languages or countries.
"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Measure the labels and write results/EVALS.md.")
    parser.add_argument("--ollama", type=int, default=0, metavar="N", help="first label N complaints with Ollama")
    options = parser.parse_args()
    complaints = [make_complaint(row) for row in read_sample()]
    model, model_name = load_model()
    all_chances = model.predict_proba([item.text for item in complaints])
    guesses = [str(model.classes_[row.argmax()]) for row in all_chances]

    connection = connect()
    chosen = ollama_sample(complaints, options.ollama)
    done = read_ollama(connection, {item.id for item in chosen})
    label_rows(connection, [(item.id, item.text) for item in chosen if item.id not in done], "ollama")
    ollama = read_ollama(connection, {item.id for item in ollama_sample(complaints, 50)})
    gold = read_gold(connection)
    connection.close()

    text = write_report(complaints, guesses, all_chances.max(axis=1), model_name, gold, ollama, OLLAMA_NOTE)
    REPORT.write_text(text, encoding="utf-8")
    print(f"wrote {REPORT}")


OLLAMA_NOTE = ("On 2026-12-25 the model qwen2.5:7b was not started on the owner's laptop: the model file alone needs "
               "4.4 GB of memory and only 3.0 GB was free. So there is no number to show. To measure it on a computer "
               "with enough free memory, run `python -m copilot.ai.evaluate --ollama 40`.")

if __name__ == "__main__":
    main()
