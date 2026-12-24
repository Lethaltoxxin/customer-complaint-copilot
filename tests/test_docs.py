"""Documents go stale quietly. These tests make that loud."""
import re

import pytest

from copilot.config import ROOT
from docs.make_code_book import BOOK, make_book

PAGES = ["README.md", "GUIDE.md", "PROGRESS.md", "docs/CONTRACT.md"]


def test_code_book_matches_the_real_files():
    assert BOOK.read_text(encoding="utf-8") == make_book(), "Run: python -m docs.make_code_book"


def anchors(text):
    """The names that GitHub gives to headings."""
    text = re.sub(r"```.*?```", "", text, flags=re.S)
    for heading in re.findall(r"^#+ (.+)$", text, re.M):
        yield re.sub(r"[^\w\- ]", "", heading.strip().lower()).replace(" ", "-")


@pytest.mark.parametrize("page", PAGES)
def test_links_point_to_something_real(page):
    text = (ROOT / page).read_text(encoding="utf-8")
    for target in re.findall(r"\]\(([^)\s]+)\)", re.sub(r"```.*?```", "", text, flags=re.S)):
        if target.startswith(("http", "mailto")):
            continue
        path, _, anchor = target.partition("#")
        file = (ROOT / page).parent / path if path else ROOT / page
        assert file.exists(), f"{page} links to a missing file: {target}"
        if anchor:
            assert anchor in set(anchors(file.read_text(encoding="utf-8"))), f"{page}: {target}"
