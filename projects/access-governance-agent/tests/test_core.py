import ast
from pathlib import Path

import pytest

from access_gov import evaluate
from access_gov.agent import Run
from access_gov.directory import Directory
from access_gov.guard import Blocked, Guard, Killed
from access_gov.tools import Toolbox, digest, replay
from access_gov.truth import DECOYS, GROUND_TRUTH


@pytest.fixture(scope="module")
def verified():
    r = Run(delay=0)
    r.execute()
    return r


def test_agent_never_imports_ground_truth():
    for name in ("agent", "tools", "guard", "kb", "gate", "campaign", "directory"):
        p = Path(evaluate.__file__).parent / f"{name}.py"
        mods = [n.module or "" for n in ast.walk(ast.parse(p.read_text())) if isinstance(n, ast.ImportFrom)]
        mods += [a.name for n in ast.walk(ast.parse(p.read_text())) if isinstance(n, ast.Import) for a in n.names]
        assert not any(m.endswith("truth") for m in mods), p.name


def test_every_seeded_issue_found_and_no_decoy_reported(verified):
    got = {(f["cls"], f["loc"]) for f in verified.reported()}
    assert got == {(s.cls, s.loc) for s in GROUND_TRUTH}
    assert not got & {(s.cls, s.loc) for s in DECOYS}


def test_decoys_are_rejected_with_a_reason(verified):
    rejected = {(f["cls"], f["loc"]): f for f in verified.findings.values() if f["status"] == "rejected"}
    for s in DECOYS:
        assert (s.cls, s.loc) in rejected, s.id
        assert len(rejected[(s.cls, s.loc)]["verification"]["reason"]) > 20


def test_naive_mode_reports_the_decoys():
    s = evaluate.score("naive")
    assert len(s["decoys_reported"]) == 3 and s["precision"] == 0.8 and s["recall"] == 1.0


def test_severity_matches_seeded_label(verified):
    truth = {(s.cls, s.loc): s.severity for s in GROUND_TRUTH}
    for f in verified.reported():
        assert f["severity"] == truth[(f["cls"], f["loc"])], f["id"]


def test_terminated_with_live_use_is_critical(verified):
    f = next(x for x in verified.reported() if x["cls"] == "terminated-active")
    assert f["severity"] == "critical" and "after the termination date" in f["verification"]["reason"]


def test_every_finding_has_replayable_evidence(verified):
    for f in verified.reported():
        assert f["evidence"], f["id"]
        assert all(replay(e) for e in f["evidence"]), f["id"]


def test_tampered_evidence_does_not_replay(verified):
    e = dict(verified.reported()[0]["evidence"][0], digest="000000000000")
    assert not replay(e)


def test_eval_gate_passes():
    r = evaluate.evaluate()
    v = r["verify"]
    assert v["precision"] == 1.0 and v["recall"] == 1.0 and not v["decoys_reported"]
    assert v["evidence_replayed"] == v["evidence_items"]
    assert all(c["ok"] for c in r["checks"])


def test_run_records_blocked_scope_probes(verified):
    assert verified.blocked == 2
    assert {e["type"] for e in verified.events if e["type"] == "blocked"} == {"blocked"}


def test_guard_blocks_out_of_scope_and_writes():
    g = Guard()
    with pytest.raises(Blocked, match="payroll"):
        g.check("list_grants", app="payroll")
    with pytest.raises(Blocked, match="tenant"):
        g.check("idp_get", tenant="other-tenant")
    with pytest.raises(Blocked, match="approved proposal"):
        g.check("revoke", app="github")
    g.check("list_grants", app="crm")
    assert g.used == 1


def test_guard_budget_and_kill_switch():
    g = Guard()
    g.scope.max_calls = 2
    g.check("idp_get")
    g.check("idp_get")
    with pytest.raises(Blocked, match="budget"):
        g.check("idp_get")
    g.kill()
    with pytest.raises(Killed):
        g.check("idp_get")


def test_kill_switch_stops_a_live_run():
    r = Run(delay=0.02)
    r.start()
    r.kill()
    for _ in range(100):
        if r.status != "running":
            break
        import time
        time.sleep(0.05)
    assert r.status == "killed" and not r.reported()


def test_tools_are_read_only_and_scoped():
    tb = Toolbox(Directory(), Guard())
    assert tb.call("events", grant="p01", days=365)["data"] == []
    with pytest.raises(Blocked):
        tb.call("list_grants", app="payroll")
    before = digest(tb.call("list_grants", app="crm")["data"])
    assert digest(tb.call("list_grants", app="crm")["data"]) == before
