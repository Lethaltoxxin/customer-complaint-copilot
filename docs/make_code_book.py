"""Write docs/CODE_BOOK.md: every file of the project, in the order you would type it.

Run:  python -m docs.make_code_book
A test compares the book with the real files, so the two can never disagree.
"""
import re

from copilot.config import ROOT

BOOK = ROOT / "docs" / "CODE_BOOK.md"

# Part title -> files, in the order they are needed. A * takes every match, sorted.
PARTS = [
    ("Part 1: Settings", ["requirements.txt", ".env.example", ".gitignore", "copilot/__init__.py",
                          "copilot/config.py"]),
    ("Part 2: Data and database", ["copilot/download.py", "copilot/setup_db.py", "sql/01_staging.sql",
                                   "sql/02_star_schema.sql", "sql/03_load_star.sql", "sql/05_app_tables.sql",
                                   "sql/04_report_views.sql", "copilot/load.py", "copilot/migrate.py"]),
    ("Part 3: The 20 questions", ["sql/questions/*.sql", "copilot/questions.py"]),
    ("Part 4: Daily pipeline", ["copilot/pipeline/*", "dags/*.py"]),
    ("Part 5: AI labels, spikes and evals", ["copilot/ai/*"]),
    ("Part 6: Policies, search and drafts", ["policies/*.md", "copilot/rag/*"]),
    ("Part 7: API and app", ["copilot/api/*", "app/.streamlit/config.toml", "app/*.py", "app/screens/*.py"]),
    ("Part 8: Monitoring and checks", ["copilot/monitor.py", "copilot/check.py"]),
    ("Part 9: Docker and GitHub Actions", ["Dockerfile", ".dockerignore", "docker/*", "docker-compose.yml",
                                           ".github/workflows/*.yml"]),
    ("Part 10: Tests", ["tests/conftest.py", "tests/test_*.py"]),
]
LANGUAGE = {".py": "python", ".sql": "sql", ".yml": "yaml", ".md": "markdown", ".toml": "toml", ".sh": "bash"}


def files_of(patterns):
    """Turn the patterns of one part into real files, without repeats."""
    seen = []
    for pattern in patterns:
        # Windows and Linux sort capital letters differently, so compare names in small letters.
        for path in sorted(ROOT.glob(pattern), key=lambda path: path.as_posix().lower()):
            if path.is_file() and "__pycache__" not in path.parts and path not in seen:
                seen.append(path)
    return seen


def make_book():
    """Return the whole book as one text."""
    contents, body = [], []
    for title, patterns in PARTS:
        files = files_of(patterns)
        if not files:
            continue
        anchor = re.sub(r"[^a-z0-9 -]", "", title.lower()).replace(" ", "-")
        contents.append(f"- [{title}](#{anchor}): {len(files)} files")
        body.append(f"\n---\n\n## {title}\n")
        for path in files:
            name = path.relative_to(ROOT).as_posix()
            code = path.read_text(encoding="utf-8").rstrip("\n")
            body.append(f"### `{name}`\n")
            if not code:
                body.append("This file is empty. It only tells Python that the folder holds code to import.\n")
                continue
            # The fence must be longer than any fence inside the file.
            fence = "`" * max(3, 1 + max((len(f) for f in re.findall(r"`{3,}", code)), default=0))
            body.append(f"{fence}{LANGUAGE.get(path.suffix, 'text')}\n{code}\n{fence}\n")
    intro = ["# Code book: every file, in the order you would type it\n",
             "Made by `python -m docs.make_code_book`. Do not edit it by hand.\n",
             "**How to use it:** follow [GUIDE.md](../GUIDE.md) for the why, and type the code from here. "
             "Make each file at the path in its heading. After each part, run its tests before you go on.\n",
             "**Not in the book:** the data (you download it), `.env` (your own passwords), "
             "and the Power BI files (you build those by clicking, see Chapter 3).\n", "## Contents\n"]
    return "\n".join(intro + contents + body) + "\n"


if __name__ == "__main__":
    BOOK.write_text(make_book(), encoding="utf-8", newline="\n")
    print(f"Wrote {BOOK.relative_to(ROOT)}: {len(make_book().splitlines()):,} lines")
