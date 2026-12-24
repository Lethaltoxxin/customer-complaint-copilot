"""Run the 20 business questions and save the answers in results/ANSWERS.md.

Run:  python -m copilot.questions
"""
from pathlib import Path

from copilot.config import RESULTS_DIR, SQL_DIR, connect

QUESTION_DIR = SQL_DIR / "questions"


def question_files() -> list[Path]:
    return sorted(QUESTION_DIR.glob("q*.sql"))


def header(path: Path, label: str) -> str:
    """Read the '-- Question:' or '-- Why:' line at the top of a file."""
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith(f"-- {label}:"):
            return line.split(":", 1)[1].strip()
    raise ValueError(f"{path.name} has no '-- {label}:' line")


def answer(connection, path: Path) -> tuple[list[str], list[tuple]]:
    cursor = connection.cursor()
    cursor.execute(path.read_text(encoding="utf-8"))
    return list(cursor.column_names), cursor.fetchall()


def as_table(columns: list[str], rows: list[tuple]) -> str:
    def cell(value) -> str:
        return "" if value is None else str(value).replace("|", "\\|")

    lines = ["| " + " | ".join(columns) + " |", "|" + "---|" * len(columns)]
    return "\n".join(lines + ["| " + " | ".join(map(cell, row)) + " |" for row in rows])


def main() -> None:
    connection = connect()
    parts = [
        "# Answers to the 20 business questions",
        "Made by `python -m copilot.questions` from a random sample of 20,000 complaints with text, "
        "received May to July 2026. The CFPB says its data is not a statistical sample of all customers, "
        "so read these as facts about this sample only.",
    ]
    for number, path in enumerate(question_files(), start=1):
        columns, rows = answer(connection, path)
        parts += [f"## {number}. {header(path, 'Question')}", f"*{header(path, 'Why')}*",
                  as_table(columns, rows), f"SQL: [`{path.name}`](../sql/questions/{path.name})"]
        print(f"{path.stem}: {len(rows)} rows")
    connection.close()
    RESULTS_DIR.mkdir(exist_ok=True)
    (RESULTS_DIR / "ANSWERS.md").write_text("\n\n".join(parts) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
