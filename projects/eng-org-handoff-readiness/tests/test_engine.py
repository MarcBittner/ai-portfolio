from eoh import engine
from eoh.library import ORG, SYSTEMS


def test_selftest_all_pass():
    assert all(r["ok"] for r in engine.selftest())
    assert engine.evalset()["ok"]


def test_baseline_findings_and_score():
    r = engine.readiness(set())
    assert r["by_code"]["CRED"] == 8 and r["by_code"]["OWNER"] == 1
    assert r["met"] == 0 and r["score"] == 53


def test_fix_moves_milestone():
    before = engine.readiness(set())["milestones"][0]["n"]
    after = engine.readiness({"S02:CRED"})["milestones"][0]["n"]
    assert after == before + 1


def test_runbook_fix_creates_exit_test_finding():
    r = engine.readiness({"S03:RUNBOOK"})
    codes = {f["code"] for f in r["findings"] if f["system"] == "S03"}
    assert "RUNBOOK" not in codes and "EXIT" in codes


def test_original_data_is_not_mutated():
    engine.readiness({"S02:CRED", "S11:CRED"})
    assert next(s for s in SYSTEMS if s["id"] == "S02")["cred"] != ORG


def test_eval_gate_blocks_candidate_only():
    assert engine.eval_gate("v14")["verdict"] == "ALLOW"
    g = engine.eval_gate("v15")
    assert g["verdict"] == "BLOCK" and any(r.startswith("phi_leak") for r in g["reasons"])


def test_recon_gate():
    out = {r["load"]: r for r in engine.recon_gate()}
    assert out["claims-load"]["verdict"] == "ALLOW"
    assert out["settlements-load"]["verdict"] == "BLOCK" and out["settlements-load"]["delta"] == 750.0


def test_calibration_flags_lenient_interviewer_and_flips_a_decision():
    c = engine.calibration()
    lenient = max(c["interviewers"], key=lambda i: i["offset"])
    assert lenient["name"] == "Eng lead A" and lenient["offset"] > 0.5
    c1 = next(k for k in c["candidates"] if k["id"] == "C1")
    assert c1["raw_hire"] and not c1["hire"]
