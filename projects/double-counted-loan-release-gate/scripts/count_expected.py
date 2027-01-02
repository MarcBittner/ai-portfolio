"""Writes golden/expected.json: the right figure of every test question, counted by src/bankcount."""

import json
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bankcount.count import Book  # noqa: E402


def expected() -> dict:
    book = Book(ROOT / "data")
    questions = yaml.safe_load((ROOT / "golden" / "questions.yaml").read_text())
    return {q["id"]: book.figure(q["ask"]) for q in questions if q["ask"]}


if __name__ == "__main__":
    lines = [f"  {json.dumps(k)}: {json.dumps(v)}" for k, v in expected().items()]
    (ROOT / "golden" / "expected.json").write_text("{\n" + ",\n".join(lines) + "\n}\n")
