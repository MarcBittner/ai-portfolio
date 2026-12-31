"""Nothing in this project may ever open the file that hides a program."""

import ast
import sys
from pathlib import Path

from fastapi.testclient import TestClient

from modelcheck.app import app

ROOT = Path(__file__).resolve().parents[1]
LOADERS = {"load", "loads", "Unpickler", "_Unpickler", "read_pickle"}
# Set by the hook below: Python raises this event every time an unpickler fetches a function, C or Python.
SEEN: list[tuple] = []
sys.addaudithook(lambda event, args: SEEN.append(args) if event == "pickle.find_class" else None)


def test_the_only_unpickler_in_the_project_is_the_restricted_one_in_convert():
    found = []
    for path in [*ROOT.glob("src/**/*.py"), *ROOT.glob("tools/*.py"), *ROOT.glob("tests/*.py")]:
        for node in ast.walk(ast.parse(path.read_text())):
            if isinstance(node, ast.ImportFrom) and node.module in ("pickle", "_pickle", "joblib", "dill", "torch"):
                found.append((path.name, f"from {node.module}"))
            if not isinstance(node, ast.Attribute) or not isinstance(node.value, ast.Name):
                continue
            if node.value.id in ("pickle", "_pickle", "joblib", "dill", "torch") and node.attr in LOADERS:
                found.append((path.name, f"{node.value.id}.{node.attr}"))
            if node.value.id in ("np", "numpy") and node.attr == "load":
                found.append((path.name, "numpy.load"))
    assert found == [("convert.py", "pickle.Unpickler")]


def test_every_action_on_the_bad_file_runs_nothing(capfd):
    SEEN.clear()
    c = TestClient(app)
    for _ in range(2):
        assert c.post("/api/check", json={"file": "spam-filter.pkl"}).status_code == 200
        assert c.post("/api/convert", json={"file": "spam-filter.pkl"}).status_code == 409
    assert SEEN == []
    assert "hidden inside a model file" not in "".join(capfd.readouterr())


def test_the_hook_does_see_an_allowed_load():
    SEEN.clear()
    assert TestClient(app).post("/api/convert", json={"file": "doc-tagger.pkl"}).status_code == 200
    assert ("builtins", "exec") not in SEEN and ("numpy", "ndarray") in SEEN
