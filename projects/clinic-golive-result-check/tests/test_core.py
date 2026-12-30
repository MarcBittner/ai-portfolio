import pytest

from golivecheck import engine, sample
from golivecheck.hl7 import BadMessage, parse


def test_the_clinician_field_is_obr_16():
    assert parse(sample.EXAMPLE)["clinician"] == "D101"


def test_as_installed_three_urgent_results_are_missed_or_held():
    report = engine.replay([])
    urgent = [r for r, want in zip(report["rows"], sample.EXPECTED, strict=True) if want == "urgent"]
    assert [r["queue"] for r in urgent] == ["held", "routine", "held", "held"]
    assert not report["ready"]
    assert "7.9 mIU/L: Shown twice." in report["note"]
    assert report["counts"] == {"missed": 1, "held": 6, "twice": 1, "stale": 1, "wrong": 0}


def test_every_change_together_is_a_go_with_one_owned_item():
    report = engine.replay(engine.FIX_IDS)
    assert report["ready"] and report["correct"] == report["total"] == 14
    assert [r["queue"] for r in report["rows"]] == sample.EXPECTED
    assert "Decision: GO" in report["note"] and "Owner: front desk" in report["note"]


@pytest.mark.parametrize("missing", engine.FIX_IDS)
def test_each_change_is_needed(missing):
    assert not engine.replay([f for f in engine.FIX_IDS if f != missing])["ready"]


def test_own_message_is_routed_by_the_ranges():
    assert engine.one(sample.EXAMPLE, [])["queue"] == "routine"
    assert engine.one(sample.EXAMPLE, ["ranges"])["queue"] == "urgent"


@pytest.mark.parametrize(
    "text, field",
    [
        ("hello", "MSH"),
        (sample.EXAMPLE.replace("|2.8|", "|high|"), "OBX-5"),
        (sample.EXAMPLE.replace("LF1012", ""), "PID-3"),
        (sample.EXAMPLE.split("\nOBX")[0], "OBX"),
    ],
)
def test_a_bad_message_names_the_field(text, field):
    with pytest.raises(BadMessage, match=field):
        parse(text)
