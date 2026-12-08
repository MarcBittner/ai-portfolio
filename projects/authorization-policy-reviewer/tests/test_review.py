import inspect

from authz_review import agent
from authz_review.agent import Run
from authz_review.engine import check
from authz_review.evaluate import GATE, evaluate, score
from authz_review.guard import Guard, Scope
from authz_review.target import DECOYS, GROUND_TRUTH, build_store


def run_once(mode="verify"):
    r = Run(mode=mode, delay=0, use_llm=False)
    r.execute()
    return r


def test_gate_and_every_class_found():
    r = run_once()
    s = score(r)
    assert r.status == "done"
    assert s["precision"] >= GATE["precision"] and s["recall"] >= GATE["recall"] and s["decoys_reported"] == 0
    assert s["true_positives"] == 12 and not s["missed"]
    assert s["severity_agreement"] == 1.0


def test_decoys_are_rejected_with_a_reason():
    r = run_once()
    rejected = {(f["cls"], f["path"]): f for f in r.board.findings("rejected")}
    for d in DECOYS:
        f = rejected[(d.cls, d.path)]
        assert f["verification"]["reason"]
        assert f["evidence"], "a rejection also carries the query that cleared it"


def test_without_verifier_decoys_leak():
    s = score(run_once("naive"))
    assert s["decoys_reported"] == 3 and s["precision"] < GATE["precision"]


def test_every_finding_has_replayable_evidence():
    store = build_store()
    for f in run_once().reported():
        assert f["evidence"] and f["repro"], f["id"]
        q = f["repro"]
        again = check(store, q["resource"], q["permission"], q["subject"], q["at"])
        expected = (not again.allowed) if f["cls"] == "dead-grant" else (again.allowed or again.cycle)
        assert expected, f"{f['id']} does not reproduce"


def test_every_fix_is_reproved_and_keeps_legitimate_access():
    for f in run_once().reported():
        fc = f["fix_check"]
        assert fc and fc["fixed"], f["id"]
        assert fc["still_works"] is not False, f["id"]


def test_agent_never_reads_ground_truth():
    src = inspect.getsource(agent)
    assert "GROUND_TRUTH" not in src and "DECOYS" not in src
    assert len(GROUND_TRUTH) == 12 and len(DECOYS) == 3


def test_guard_scope_readonly_budget_and_kill():
    g = Guard(Scope(max_checks=2))
    g.allow("docs", "check")
    for ns, op in (("billing-prod", "check"), ("docs", "write_relationships")):
        try:
            g.allow(ns, op)
        except Exception as e:  # noqa: BLE001
            assert "outside" in str(e) or "read-only" in str(e)
        else:
            raise AssertionError("not blocked")
    g.allow("docs", "check")
    try:
        g.allow("docs", "check")
    except Exception as e:  # noqa: BLE001
        assert "budget" in str(e)
    else:
        raise AssertionError("budget not enforced")


def test_out_of_scope_leads_are_refused_in_a_run():
    r = run_once()
    assert r.blocked == 2
    kinds = [e["reason"] for e in r.events if e["type"] == "blocked"]
    assert any("outside" in k for k in kinds) and any("read-only" in k for k in kinds)


def test_kill_switch_stops_a_run():
    r = Run(delay=0.02, use_llm=False)
    r.start()
    r.kill()
    r.thread.join(5)
    assert r.status == "killed" and r.events[-1]["type"] == "killed"


def test_evaluate_offline():
    e = evaluate()
    assert e["verify"]["gate_pass"] and not e["naive"]["gate_pass"]
