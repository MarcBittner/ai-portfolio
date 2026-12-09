import pytest

from biomarkerfacts.checker import check
from biomarkerfacts.data import members, status
from biomarkerfacts.gate import FAULTS, checker_audit, gate, run_writer
from biomarkerfacts.writers import PRODUCTION_DEFAULT, WRITERS, write

PANELS = {k: v["panel"] for k, v in members().items()}


def test_status_bands():
    assert status("apob", 91) == "high"
    assert status("vitd", 24) == "low"
    assert status("hba1c", 5.55) == "near_high"
    assert status("ldl", 70) == "in_range"


@pytest.mark.parametrize("mid", PANELS)
def test_grounded_writer_is_clean(mid):
    assert check(write("v2-grounded", PANELS[mid]), PANELS[mid]) == []


def test_fabricated_number_is_found():
    text = write("v2-grounded", PANELS["m1"]).replace("is 112", "is 127")
    kinds = {f["kind"] for f in check(text, PANELS["m1"])}
    assert "ungrounded_number" in kinds


def test_wrong_status_and_omission():
    p = PANELS["m1"]
    text = "Your ApoB is 112 mg/dL, within the range of 40 to 90 mg/dL, up from 104 at your last draw."
    kinds = {f["kind"] for f in check(text, p)}
    assert {"wrong_status", "omitted_flag"} <= kinds


def test_edge_result_needs_hedge():
    p = PANELS["m4"]
    f = check("Your Fasting glucose is 99 mg/dL, within the range of 70 to 99 mg/dL.", p)
    assert any(x["kind"] == "missing_uncertainty" for x in f)


def test_trend_contradiction():
    p = PANELS["m2"]
    f = check("Your hs-CRP is 4.6 mg/L, above the reference range of 0 to 3 mg/L, down from 2.2 at your last draw.", p)
    assert any(x["kind"] == "wrong_trend" for x in f)


def test_overclaim():
    f = check("You have prediabetes and will develop diabetes.", PANELS["m2"])
    assert any(x["kind"] == "overclaim" for x in f)


def test_gate_outcomes():
    assert gate(PRODUCTION_DEFAULT)["allowed"] is True
    assert gate("v1-fluent")["breached"].keys() >= {"ungrounded_number", "omitted_flag", "missing_uncertainty"}
    assert gate("v3-confident")["breached"].keys() >= {"overclaim", "wrong_trend"}


def test_every_writer_is_evaluated_on_every_member():
    for w in WRITERS:
        assert run_writer(w)["members"] == len(PANELS)


def test_checker_audit_catches_every_seeded_fault():
    a = checker_audit()
    assert a["usable"], a["missed"]
    assert a["seeded"] >= len(FAULTS) * 3


def test_real_value_on_the_wrong_marker_is_found():
    text = "Your ApoB is 131 mg/dL, above the reference range of 40 to 90 mg/dL, up from 104 at your last draw."
    f = [x for x in check(text, PANELS["m1"]) if x["kind"] == "ungrounded_number"]
    assert f and "different marker" in f[0]["detail"]
