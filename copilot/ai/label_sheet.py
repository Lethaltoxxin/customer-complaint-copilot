"""Make a sheet of 200 complaints for a person to label by hand, then read it back.

Run:  python -m copilot.ai.label_sheet                    makes data/labels/label_sheet.csv
      (fill in the topic and urgency columns, for example in Excel, and save as CSV)
      python -m copilot.ai.label_sheet --import --by NAME  saves the filled rows in human_label

The 200 complaints are ONE fixed list, saved in label_set.json. The sheet, the app and
evaluate.py all read it with label_ids(), so every label a person makes counts.

The sheet shows no silver label and no AI label, so they cannot influence the person.
"""
import argparse
import csv
import json
import random
from functools import lru_cache
from pathlib import Path

from copilot.ai.data import make_complaint, text_key
from copilot.ai.taxonomy import TOPICS, URGENCIES
from copilot.config import RANDOM_SEED, ROOT, connect
from copilot.load import read_sample

SHEET = ROOT / "data" / "labels" / "label_sheet.csv"
LABEL_SET = Path(__file__).with_name("label_set.json")
GUIDE = SHEET.with_name("how_to_label.txt")
SHEET_SIZE = 200
COLUMNS = ["complaint_id", "topic", "urgency", "text"]

HOW_TO = """HOW TO LABEL

Read the text and fill in two columns. Judge only from the text. If you are not sure, take the
main thing the person wants fixed. Leave a row empty if you cannot decide. Do not look at the
AI labels first. Do not change complaint_id. In Excel, save as "CSV UTF-8".

TOPIC, one of:
""" + "\n".join(f"  {name}: {meaning}" for name, meaning in TOPICS.items()) + """

URGENCY, one of:
  high: may soon lose home, car, wages or access to money, has a medical need, or fraud is still going on
  medium: real harm that is not immediate: past fraud, a lawsuit, harassment, money hardship
  low: everything else
"""


@lru_cache(maxsize=1)
def read_label_set() -> tuple[int, ...]:
    return tuple(json.loads(LABEL_SET.read_text(encoding="utf-8")))


def label_ids() -> list[int]:
    """The complaint ids that people label by hand, in the order to show them. Needs no raw data."""
    return list(read_label_set())


def pick(complaints, size=SHEET_SIZE, seed=RANDOM_SEED) -> list:
    """How label_set.json was made: the same number for each silver topic, and no copied texts."""
    shuffled = sorted(complaints, key=lambda item: item.id)
    random.Random(seed).shuffle(shuffled)
    per_topic, chosen, used_texts = size // len(TOPICS), [], set()
    for topic in TOPICS:
        found = 0
        for item in shuffled:
            if found == per_topic:
                break
            if item.topic == topic and text_key(item.text) not in used_texts:
                used_texts.add(text_key(item.text))
                chosen.append(item)
                found += 1
    random.Random(seed).shuffle(chosen)   # mix the topics, so the order gives nothing away
    return chosen


def write_sheet(chosen, path) -> None:
    if path.exists():
        raise SystemExit(f"{path} already exists and may hold your labels. Move it away first.")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(COLUMNS)
        for item in chosen:
            # Excel runs text that starts with = + - or @ as a formula. A quote mark in front stops that.
            text = "'" + item.text if item.text.lstrip()[:1] in "=+-@" else item.text
            writer.writerow([item.id, "", "", text])


def read_sheet(path) -> tuple[list[tuple], list[str]]:
    """Return (good rows, problems). Rows with both columns empty are simply not labelled yet."""
    good, problems = [], []
    with path.open(encoding="utf-8-sig", newline="") as file:
        for number, row in enumerate(csv.DictReader(file), start=1):
            topic, urgency = (row["topic"] or "").strip().lower(), (row["urgency"] or "").strip().lower()
            if not topic and not urgency:
                continue
            if topic not in TOPICS or urgency not in URGENCIES or not row["complaint_id"].strip().isdigit():
                problems.append(f"complaint number {number} in the sheet: topic '{topic}', urgency '{urgency}'")
            else:
                good.append((int(row["complaint_id"]), topic, urgency))
    return good, problems


def save_human_labels(connection, rows, labeled_by) -> int:
    """Save the labels. If the same person labels a complaint again, the new label replaces the old one."""
    connection.cursor().executemany(
        "INSERT INTO human_label (complaint_id, labeled_by, topic, urgency) VALUES (%s, %s, %s, %s) AS new "
        "ON DUPLICATE KEY UPDATE topic = new.topic, urgency = new.urgency, labeled_at = CURRENT_TIMESTAMP",
        [(complaint_id, labeled_by, topic, urgency) for complaint_id, topic, urgency in rows])
    connection.commit()
    return len(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description="Make or import the sheet for labelling by hand.")
    parser.add_argument("--import", dest="read_back", action="store_true", help="save the filled sheet in MySQL")
    parser.add_argument("--by", help="name of the person who labelled")
    options = parser.parse_args()
    if not options.read_back:
        by_id = {int(row[0]): make_complaint(row) for row in read_sample()}
        write_sheet([by_id[complaint_id] for complaint_id in label_ids()], SHEET)
        GUIDE.write_text(HOW_TO, encoding="utf-8")
        print(f"Made {SHEET} and {GUIDE.name}. Now a person fills in topic and urgency.")
        return
    if not options.by:
        raise SystemExit("Say who labelled: --by NAME")
    rows, problems = read_sheet(SHEET)
    if problems:
        raise SystemExit("Nothing saved. Fix these first:\n" + "\n".join(problems[:20]))
    if not rows:
        raise SystemExit("Nothing saved. The sheet has no labels yet.")
    connection = connect()
    print(f"labels saved: {save_human_labels(connection, rows, options.by)} of {SHEET_SIZE}")
    connection.close()


if __name__ == "__main__":
    main()
