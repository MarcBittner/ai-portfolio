import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load(path):
    return json.loads((ROOT / path).read_text())


def test_sixty_faults_with_right_answers_and_enough_no_part_cases():
    faults = load("src/faultpart/data/faults.json")
    key = load("evalkey/answers.json")
    assert [f["n"] for f in faults] == list(range(1, 61)) == [k["n"] for k in key]
    assert sum(k["part"] is None for k in key) >= 15


def test_app_never_imports_the_right_answers():
    for path in (ROOT / "src").rglob("*"):
        if path.is_file() and path.suffix in {".py", ".js", ".html"}:
            text = path.read_text()
            assert "evalkey" not in text and "answers.json" not in text, path
