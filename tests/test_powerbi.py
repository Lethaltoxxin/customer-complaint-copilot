"""Check the Power BI project files without opening Power BI.

These tests catch the usual ways a dashboard breaks: a column that no longer
exists in MySQL, a chart that uses a deleted formula, or saved data in Git.
"""
import json
import re

import pytest

from copilot.config import ROOT

POWERBI = ROOT / "powerbi"
TABLES = POWERBI / "ComplaintCopilot.SemanticModel" / "definition" / "tables"
PAGES = POWERBI / "ComplaintCopilot.Report" / "definition" / "pages"


def name(text):
    return text.strip().strip("'")


def read_model():
    """Return {table: {"view": ..., "fields": set, "sources": set}}."""
    model = {}
    for path in TABLES.glob("*.tmdl"):
        text = path.read_text(encoding="utf-8")
        table = name(re.search(r"^table (.+)$", text, re.M).group(1))
        view = re.search(r'Item = "(\w+)"', text)
        columns = {name(c) for c in re.findall(r"^\tcolumn (.+)$", text, re.M)}
        measures = {name(m) for m in re.findall(r"^\tmeasure (.+?) =", text, re.M)}
        renames = re.findall(r'\{"(\w+)", "([^"]+)"\}', text)
        model[table] = {"view": view and view.group(1), "fields": columns | measures,
                        "sources": {old for old, new in renames}}
    return model


def fields_used(node):
    """Find every (table, field) that a chart asks for."""
    if isinstance(node, dict):
        for kind in ("Column", "Measure"):
            if kind in node and "Property" in node[kind]:
                yield node[kind]["Expression"]["SourceRef"]["Entity"], node[kind]["Property"]
        for value in node.values():
            yield from fields_used(value)
    elif isinstance(node, list):
        for value in node:
            yield from fields_used(value)


def test_every_json_file_can_be_read():
    files = list(POWERBI.rglob("*.json"))
    assert len(files) > 30
    for path in files:
        json.loads(path.read_text(encoding="utf-8"))


def test_every_chart_uses_fields_that_exist():
    model = read_model()
    visuals = list(PAGES.rglob("visual.json"))
    assert visuals
    for path in visuals:
        for table, field in fields_used(json.loads(path.read_text(encoding="utf-8"))):
            assert field in model[table]["fields"], f"{path.parent.name}: {table}[{field}]"


@pytest.mark.parametrize("table", sorted(t for t, m in read_model().items() if m["view"]))
def test_every_column_exists_in_mysql(db, table):
    part = read_model()[table]
    cursor = db.cursor()
    cursor.execute(f"SELECT * FROM {part['view']} LIMIT 0")
    in_mysql = set(cursor.column_names)
    cursor.fetchall()
    assert part["sources"] <= in_mysql


def test_no_data_or_password_is_saved_in_the_project():
    for path in POWERBI.rglob("*"):
        if path.is_file() and ".pbi" not in path.parts:
            assert path.suffix not in {".abf", ".pbix"}
            if path.suffix != ".md":
                assert "password" not in path.read_text(encoding="utf-8").lower()
