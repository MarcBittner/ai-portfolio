import pytest

from spp import engine, seed
from spp.engine import Workspace


@pytest.fixture()
def w():
    return Workspace("t")


def test_stale_evidence_halves_a_control():
    c = next(c for c in seed.CONTROLS if c["id"] == "P02")
    assert engine.age_days(c["evidence"]) > seed.STALE_DAYS
    assert engine.effectiveness(c) == 0.5


def test_residual_is_lower_with_fresh_controls(w):
    k1 = w.risks["K1"]
    before = engine.residual(k1, w.controls)
    w.controls["P02"]["evidence"] = "2026-12-01"
    assert engine.residual(k1, w.controls) <= before


def test_over_appetite_risks_and_acceptance_rules(w):
    over = [r for r in w.risk_list() if r["over_appetite"]]
    assert {r["id"] for r in over} >= {"K5", "K4"}
    with pytest.raises(ValueError, match="180"):
        w.decide_risk("K5", "accept", "Chief Operating Officer", 400, "")
    with pytest.raises(ValueError, match="named executive"):
        w.decide_risk("K5", "accept", "", 90, "")
    with pytest.raises(ValueError, match="within appetite"):
        w.decide_risk("K9", "accept", "Chief Financial Officer", 90, "")
    before = w.board()["risks_needing_decision"]
    w.decide_risk("K5", "accept", "Chief Operating Officer", 90, "")
    assert w.board()["risks_needing_decision"] == before - 1


def test_dsar_clocks_differ_by_law(w):
    by = {d["id"]: d for d in w.dsar_list()}
    assert by["DS-1041"]["state"] == "overdue" and by["DS-1041"]["window"] == 45
    assert by["DS-1042"]["state"] == "overdue" and by["DS-1042"]["window"] == 30
    assert by["DS-1053"]["state"] == "closed"


def test_extension_rules(w):
    with pytest.raises(ValueError, match="before the deadline"):
        w.extend_dsar("DS-1041", "needs more time to collect from systems", "x")
    with pytest.raises(ValueError, match="reason"):
        w.extend_dsar("DS-1046", "short", "x")
    v = w.extend_dsar("DS-1046", "request spans several systems and needs more time", "x")
    assert v["days_left"] == 31 and v["extended"]
    with pytest.raises(ValueError):
        w.extend_dsar("DS-1046", "request spans several systems and needs more time", "x")


def test_advance_to_closed(w):
    for _ in range(4):
        w.advance_dsar("DS-1050", "x")
    assert w.dsars["DS-1050"]["status"] == "closed"
    with pytest.raises(ValueError):
        w.advance_dsar("DS-1050", "x")


def test_data_map_findings(w):
    by = {a["id"]: {f["code"] for f in a["findings"]} for a in w.activity_list()}
    assert by["A3"] == {"no-pia", "over-retained", "no-transfer"}
    assert by["A1"] == set()
    w.plan_pia("A3", "Privacy lead", 30)
    assert w.board()["pia_missing"] == 2
    with pytest.raises(ValueError):
        w.plan_pia("A1", "Privacy lead", 30)


def test_vendor_tiers_and_approval_rule(w):
    by = {v["id"]: v for v in w.vendor_list()}
    assert by["V3"]["tier"] == "critical" and by["V1"]["tier"] == "clear" and by["V2"]["tier"] == "high"
    with pytest.raises(ValueError, match="outright"):
        w.decide_vendor("V3", "approve", "Reviewer", "")
    with pytest.raises(ValueError, match="conditions"):
        w.decide_vendor("V3", "conditional", "Reviewer", "")
    w.decide_vendor("V3", "conditional", "Reviewer", "sign DPA and no-training clause first")
    assert w.board()["vendors_critical"] == 2


def test_audit_chain_detects_tampering(w):
    w.advance_dsar("DS-1043", "a")
    w.advance_dsar("DS-1043", "a")
    assert w.verify_chain()
    w.audit[0]["text"] = "edited"
    assert not w.verify_chain()


def test_breach_clock_deadlines():
    b = engine.breach_clock("b2")
    gdpr_like = next(r for r in b["rows"] if r["region"] == "UK")
    assert gdpr_like["hours_left"] == 2
    assert any(r["state"] == "overdue" for r in engine.breach_clock("b3")["rows"])
    with pytest.raises(KeyError):
        engine.breach_clock("nope")


def test_summary_check_rejects_invented_figures(w):
    b = w.board()
    good = (f"Posture is {b['overall']} of 100 with {b['risks_over_appetite']} risks over appetite, {b['dsar_overdue']} overdue requests, "
            f"{b['pia_missing']} activities without a PIA and {b['vendors_critical']} critical vendors.")
    assert engine.verify_summary(good, b)[0]
    assert not engine.verify_summary(good + " Fines could reach 4 percent.", b)[0]
    assert not engine.verify_summary(f"Posture is {b['overall']}.", b)[0]


def test_memo_lists_decisions(w):
    w.decide_risk("K4", "treat", "Privacy lead", 60, "enforce deletion jobs on marketing data")
    m = engine.board_memo(w, None)
    assert "K4" in m and "enforce deletion jobs" in m
