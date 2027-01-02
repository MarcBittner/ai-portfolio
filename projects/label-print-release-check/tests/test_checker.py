"""The checker on freshly drawn labels, never on the ones the page shows."""

import json
import random
import sys
from pathlib import Path

import cv2
import numpy as np
import pytest

from labelcheck import decide, make_labels, measure

DATA = Path(__file__).resolve().parents[1] / "src" / "labelcheck" / "data"
RECORD = json.loads((DATA / "record.json").read_text())
LIMITS = json.loads((DATA / "limits.json").read_text()) if (DATA / "limits.json").exists() else None


def check(fault, odd, seed, setting="middle"):
    rng = random.Random(seed)
    photo = make_labels.make_one(RECORD, fault, odd, rng, make_labels.roll_settings(rng))
    return decide.decide(measure.measure(photo, RECORD), RECORD, LIMITS, setting)


@pytest.mark.parametrize("seed", range(3))
@pytest.mark.parametrize("fault", ["mismatch", "old_artwork"])
def test_wrong_content_is_held_even_at_loose(fault, seed):
    assert check(fault, None, 900 + seed, "loose")["decision"] == "person"


def test_a_missing_minus_sign_is_held_even_at_loose(monkeypatch):
    def lose_minus(image, record, rng, strength):
        cell = next(c for c in make_labels._cells(record, "storage") if c.char == "-")
        image[cell.y : cell.y + cell.h, cell.x : cell.x + cell.w] = make_labels.PAPER

    monkeypatch.setattr(make_labels, "_fade_sign", lose_minus)
    result = check("sign", None, 41, "loose")
    assert result["decision"] == "person" and "minus sign" in result["reason"]


def test_a_speck_in_the_margin_passes_at_middle():
    passed = [check(None, "margin_speck", 300 + seed)["decision"] == "pass" for seed in range(5)]
    assert all(passed), passed


def test_a_photo_without_the_label_is_held():
    blank = np.full((460, 700), 120, np.uint8)
    cv2.randn(noise := np.zeros_like(blank), 0, 6)
    result = decide.decide(measure.measure(blank + noise, RECORD), RECORD, LIMITS, "loose")
    assert (result["decision"], result["cause"]) == ("person", "straight")


def test_the_checker_never_opens_the_answers(tmp_path):
    make_labels.make_roll(RECORD, "T1", 5, ["mismatch"], [], 2, tmp_path)
    opened = []
    sys.addaudithook(lambda event, args: opened.append(str(args[0])) if event == "open" and opened is not None else None)
    measure.measure_folder(tmp_path / "photos", RECORD, 1)
    seen, opened = opened, None
    assert any(name.endswith(".jpg") for name in seen), "the hook saw the photos being read"
    assert not [name for name in seen if "answers" in name]
    for module in (measure, decide):
        source = Path(module.__file__).read_text()
        assert "make_labels" not in source and "answers" not in source
