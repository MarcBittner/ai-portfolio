"""The decision rule: what a label says is not a matter of strictness, how well it is printed is."""

import json
from pathlib import Path

import pytest

from labelcheck import decide, gs1

DATA = Path(__file__).resolve().parents[1] / "src" / "labelcheck" / "data"
RECORD = json.loads((DATA / "record.json").read_text())
LIMITS = {"version": "t", "fit": 0.6, "glare": 0.05, "content_gain": 0.15,
          "print": {"loose": 0.40, "middle": 0.25, "strict": 0.15}}
GOOD_CODE = "01095240000123401728083110TS26A117"


def measured(**change):
    base = {"id": "A-01", "roll": 1, "straight": True, "fit": 0.95, "glare": {}, "code": GOOD_CODE,
            "wrong": [], "print": {"score": 0.05, "field": "lot", "index": 4, "kind": "missing", "box": [0, 0, 1, 1]},
            "boxes": {}}
    base.update(change)
    return base


def test_check_digit_matches_the_published_example():
    # The 13-digit example 400638133393-1 of the encyclopedia article on the article number.
    assert gs1.check_digit("400638133393") == 1
    assert gs1.gtin_ok(RECORD["gtin"])


def test_code_is_split_by_identifier():
    assert gs1.split(GOOD_CODE) == {"01": "09524000012340", "17": "280831", "10": "TS26A117"}
    assert gs1.split("99123") is None


@pytest.mark.parametrize("setting", decide.SETTINGS)
@pytest.mark.parametrize("code", [
    GOOD_CODE.replace("280831", "280331"),
    GOOD_CODE.replace("TS26A117", "TS26A119"),
    GOOD_CODE.replace("09524000012340", "09524000012341"),
    "HELLO",
])
def test_a_wrong_code_is_held_at_every_setting(setting, code):
    result = decide.decide(measured(code=code), RECORD, LIMITS, setting)
    assert result["decision"] == "person" and result["cause"] == "code"


@pytest.mark.parametrize("setting", decide.SETTINGS)
def test_a_wrong_printed_date_is_held_at_every_setting(setting):
    wrong = [{"field": "expiry", "index": 16, "expected": "1", "seen": "7", "gain": 0.5, "box": [0, 0, 1, 1]}]
    result = decide.decide(measured(wrong=wrong), RECORD, LIMITS, setting)
    assert result["decision"] == "person"
    assert result["reason"].startswith("The last digit of the expiry date")
    assert result["reason"].endswith("It should be 1.") and "7" not in result["reason"]


def test_a_missing_minus_sign_is_named():
    wrong = [{"field": "storage", "index": 6, "expected": "-", "seen": " ", "gain": 0.6, "box": [0, 0, 1, 1]}]
    result = decide.decide(measured(wrong=wrong), RECORD, LIMITS, "loose")
    assert result["decision"] == "person"
    assert result["reason"].startswith("The minus sign in the storage temperature is missing")


def test_a_photo_that_cannot_be_straightened_is_never_passed():
    for setting in decide.SETTINGS:
        result = decide.decide(measured(straight=False, fit=0.0, code=None), RECORD, LIMITS, setting)
        assert (result["decision"], result["cause"]) == ("person", "straight")


def test_unreadable_code_and_glare_on_a_required_field_mean_cannot_tell():
    assert decide.decide(measured(code=None), RECORD, LIMITS, "loose")["cause"] == "unreadable"
    assert decide.decide(measured(glare={"lot": 0.2}), RECORD, LIMITS, "loose")["cause"] == "glare"


def test_strict_never_passes_what_loose_holds():
    for step in range(60):
        label = measured(print={"score": step / 100, "field": "lot", "index": 4, "kind": "extra",
                                "box": [0, 0, 1, 1]})
        held = [decide.decide(label, RECORD, LIMITS, s)["decision"] == "person" for s in decide.SETTINGS]
        assert held == sorted(held), step


def test_upper_bound_for_none_missed_in_sixty():
    from labelcheck import score

    assert score.upper_bound(0, 60) == pytest.approx(1 - 0.05 ** (1 / 60), abs=1e-6)
    assert score.one_in(score.upper_bound(0, 60)) == 20
    assert score.upper_bound(60, 60) == 1.0
