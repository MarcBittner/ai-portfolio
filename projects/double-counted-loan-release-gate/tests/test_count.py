import ast
import collections
import json
from pathlib import Path

import yaml

from bankcount.count import Book

ROOT = Path(__file__).resolve().parents[1]
QUESTIONS = yaml.safe_load((ROOT / "golden" / "questions.yaml").read_text())


def test_golden_set_has_48_12_12():
    assert collections.Counter(q["group"] for q in QUESTIONS) == {"today": 48, "county": 12, "unanswerable": 12}
    assert all((q["ask"] is None) == (q["group"] == "unanswerable") for q in QUESTIONS)


def test_expected_figures_are_what_the_second_program_counts():
    book = Book(ROOT / "data")
    saved = json.loads((ROOT / "golden" / "expected.json").read_text())
    assert saved == {q["id"]: book.figure(q["ask"]) for q in QUESTIONS if q["ask"]}


def test_second_program_shares_nothing_with_the_assistant():
    source = (ROOT / "src" / "bankcount" / "count.py").read_text()
    names = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            names |= {a.name for a in node.names}
        if isinstance(node, ast.ImportFrom):
            names.add(node.module)
    assert names == {"csv", "pathlib"}
    assert "semantic" not in source and "saved_sql" not in source
