"""The golden files the Rust tests compare with must really come from the two pandas programs."""

import io
import subprocess
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parent.parent


@pytest.mark.parametrize("name", ["prototype", "corrected"])
def test_golden_file_is_what_the_program_prints(name):
    run = subprocess.run([sys.executable, ROOT / "research" / f"{name}.py"], capture_output=True, text=True, check=True)
    now = pd.read_csv(io.StringIO(run.stdout))
    golden = pd.read_csv(ROOT / "tests" / "golden" / f"{name}.csv")
    pd.testing.assert_frame_equal(now, golden, atol=1e-5)


def test_model_file_is_what_training_gives():
    sys.path.insert(0, str(ROOT / "research"))
    import train

    saved = pd.read_csv(ROOT / "data" / "model.csv")
    pd.testing.assert_frame_equal(train.fit().reset_index(drop=True), saved, atol=2e-3)


def test_sample_files_are_what_the_generator_writes(tmp_path):
    subprocess.run([sys.executable, ROOT / "research" / "generate.py", tmp_path], check=True)
    for f in ["headlines", "bars", "train_headlines", "train_bars"]:
        assert (tmp_path / f"{f}.csv").read_text() == (ROOT / "data" / f"{f}.csv").read_text()
