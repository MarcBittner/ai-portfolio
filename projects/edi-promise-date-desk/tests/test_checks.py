"""The JavaScript tests, run under Node. Without Node they are skipped, never passed."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

from edidesk import generate

ROOT = Path(__file__).resolve().parents[1]
NODE = shutil.which("node")
# Set A is the one the rules were written against. Set B was made afterwards.
SEEDS = {"a": 20270104, "b": 771093}


def node_test(*names, env=None):
    if NODE is None:
        pytest.skip("Node is not installed, so the JavaScript was not tested")
    paths = [str(ROOT / "tests" / "js" / name) for name in names]
    done = subprocess.run([NODE, "--test", "--test-reporter=spec", *paths], capture_output=True, text=True,
                          env={**os.environ, **(env or {})}, timeout=240, check=False)
    assert done.returncode == 0, done.stdout + done.stderr
    return done.stdout


@pytest.mark.parametrize("label", ["a", "b"])
def test_count(tmp_path, label):
    import json

    files, answers = generate.count_set(SEEDS[label])
    (tmp_path / "files.json").write_text(json.dumps(files))
    (tmp_path / "answers.json").write_text(json.dumps(answers))
    out = node_test("checks.test.js", env={"COUNT_SET": str(tmp_path)})
    assert "COUNT found=56 stopped=0" in out


def test_the_answers_are_56_faulty_and_24_clean():
    for seed in SEEDS.values():
        _, answers = generate.count_set(seed)
        faults = [a["fault"] for a in answers.values()]
        assert sum(1 for f in faults if f) == 56
        assert faults.count(None) == 24
        assert set(faults) - {None} == set(generate.FAULTS)


def test_the_dates():
    node_test("plan.test.js")
