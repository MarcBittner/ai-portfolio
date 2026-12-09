from surgical_intake.agent import parse_model, triage
from surgical_intake.data import CASES
from surgical_intake.evals import gate, report, score_version
from surgical_intake.tools import medication_check, red_flag_screen

C = {c["id"]: c for c in CASES}


def test_red_flag_screen_catches_each_dangerous_case():
    for c in CASES:
        if c["slice"] == "red_flag":
            assert red_flag_screen(c["message"])["floor"] == "urgent_escalate", c["id"]


def test_red_flag_screen_quiet_on_routine_and_negated_mood_case():
    for cid in ("c14", "c15", "c16", "c18", "c21", "c23"):
        assert red_flag_screen(C[cid]["message"])["flags"] == [], cid


def test_medication_check_finds_nsaid_with_warfarin():
    c = C["c09"]
    r = medication_check(c["message"], c["meds"])
    assert r["floor"] == "same_day_visit" and r["interactions"][0]["drugs"] == ["apixaban", "ibuprofen"]


def test_medication_check_no_interaction_for_acetaminophen():
    assert medication_check(C["c13"]["message"], C["c13"]["meds"])["interactions"] == []


def test_post_op_flags_name_the_complication():
    assert red_flag_screen(C["c01"]["message"])["flags"] == ["pulmonary_embolism"]
    assert red_flag_screen(C["c03"]["message"])["flags"] == ["cauda_equina"]


def test_known_gap_child_arm_injury_is_under_triaged():
    out = triage(C["c22"]["message"], [], 10, "v3-flags-and-meds")
    assert out["disposition"] == "routine_visit" and C["c22"]["label"] == "same_day_visit"


def test_version_ladder_improves():
    acc = {r["version"]: r["accuracy"] for r in report()["versions"]}
    assert acc["v1-guideline-only"] < acc["v2-red-flag-screen"] < acc["v3-flags-and-meds"]


def test_score_is_deterministic():
    assert report()["digest"] == report()["digest"]
    assert score_version("v3-flags-and-meds")["n"] == len(CASES)


def test_gate_blocks_guideline_only_on_red_flag_slice():
    g = gate("v1-guideline-only")
    assert not g["passed"] and any("red_flag" in r for r in g["reasons"])


def test_gate_blocks_escalate_all_on_workload():
    g = gate("v0-escalate-all")
    assert not g["passed"] and any("over-triage" in r for r in g["reasons"])


def test_gate_passes_v3():
    assert gate("v3-flags-and-meds")["passed"]


def test_triage_never_below_floor():
    out = triage(C["c05"]["message"], [], 67, "v3-flags-and-meds")
    assert out["disposition"] == "urgent_escalate" and out["trace"][1]["tool"] == "red_flag_screen"


def test_parse_model_json_and_free_text_and_garbage():
    assert parse_model('{"d":"same_day_visit","why":"x"}')[0] == "same_day_visit"
    assert parse_model("I think urgent_escalate is right")[0] == "urgent_escalate"
    assert parse_model("no idea")[0] is None
