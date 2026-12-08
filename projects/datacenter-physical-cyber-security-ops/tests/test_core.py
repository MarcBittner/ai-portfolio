import inspect
import time

import pytest

from dcsec import agent
from dcsec.agent import SITE, Run
from dcsec.evaluate import evaluate, score
from dcsec.guard import Blocked, Guard, Killed, Scope
from dcsec.site import DECOYS, GROUND_TRUTH, HOST, OTHER_SITE, simulate


def full_run(mode="verify"):
    r = Run(mode=mode, delay=0, use_llm=False)
    r.execute()
    return r


def test_seed_counts():
    assert len(GROUND_TRUTH) == 12 and len(DECOYS) == 3


def test_precision_recall_against_ground_truth():
    s = score(full_run())
    assert s["recall"] == 1.0 and s["precision"] == 1.0
    assert s["decoys_reported"] == 0 and s["missed"] == []
    assert s["severity_agreement"] == 1.0 and s["gate_pass"]


def test_decoys_become_candidates_then_are_rejected_with_a_reason():
    r = full_run()
    rejected = {f["asset"] for f in r.board.findings("rejected")}
    assert rejected == {d.asset for d in DECOYS}
    assert all(f["verification"]["reason"] for f in r.board.findings("rejected"))


def test_naive_mode_reports_the_decoys():
    s = score(full_run("naive"))
    assert s["decoys_reported"] == 3 and s["precision"] == 0.8 and not s["gate_pass"]


def test_agent_never_reads_ground_truth():
    src = inspect.getsource(agent)
    assert "GROUND_TRUTH" not in src and "DECOYS" not in src


def test_every_verified_finding_has_evidence_and_replayable_repro():
    r = full_run()
    fs = r.board.findings("verified")
    assert len(fs) == 12
    for f in fs:
        assert len(f["evidence"]) >= 2
        rp = f["repro"]
        resp = SITE.handle(HOST, rp["path"], rp["params"], rp["method"])
        assert resp.status in (200, 401)


def test_scope_guard_blocks_other_site_write_action_and_budget():
    g = Guard(Scope(max_requests=2))
    with pytest.raises(Blocked, match="outside"):
        g.check(OTHER_SITE, "/doors/status", "GET")
    with pytest.raises(Blocked, match="equipment state"):
        g.check(HOST, "/bmc/power-cycle", "POST")
    with pytest.raises(Blocked, match="not permitted"):
        g.check(HOST, "/doors/status", "DELETE")
    g.check(HOST, "/doors/status", "GET")
    g.check(HOST, "/doors/status", "GET")
    with pytest.raises(Blocked, match="budget"):
        g.check(HOST, "/doors/status", "GET")


def test_run_logs_both_out_of_scope_leads_as_blocked():
    r = full_run()
    assert r.blocked == 2
    reasons = [e["reason"] for e in r.events if e["type"] == "blocked"]
    assert any("outside" in x for x in reasons) and any("equipment state" in x for x in reasons)


def test_kill_switch_stops_the_run():
    r = Run(delay=0.05, use_llm=False)
    r.start()
    time.sleep(0.25)
    r.kill()
    r.thread.join(5)
    assert r.status == "killed"
    with pytest.raises(Killed):
        r.guard.check(HOST, "/doors/status", "GET")


def test_firewall_simulation_first_match_and_disabled_rule():
    assert simulate("203.0.113.9", "10.30.1.10", 443)["rule"] == "R7"
    assert simulate("203.0.113.9", "10.30.1.10", 22) == {"verdict": "deny", "rule": "R99"}


def test_checklist_marks_failed_checks():
    r = full_run()
    c = {x["kind"]: x["state"] for x in r.checklist()}
    assert c["bmc_default"] == "fail" and len(c) == 12 and set(c.values()) == {"fail"}


def test_evaluate_offline_gate():
    e = evaluate()
    assert e["verify"]["gate_pass"] and not e["naive"]["gate_pass"]


def test_killed_run_summary_skips_the_model():
    r = Run(delay=0.05, use_llm=False)
    r.start()
    time.sleep(0.2)
    r.kill()
    r.thread.join(5)
    assert r.executive_summary()["label"].endswith("(run stopped early)")
