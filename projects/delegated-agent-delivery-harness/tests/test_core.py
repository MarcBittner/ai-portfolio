from harness import audit, evidence, planner, runs
from harness.evaluate import run as run_eval


def make(name, developer="dana"):
    sc = planner.SCENARIOS[name]
    r = runs.Run(name, developer, planner.plan(name, sc["task"], sc["docs"], False, ""), sc.get("canary_errors", 0.2))
    r.advance()
    return r


def test_gate_eval_passes():
    e = run_eval()
    assert e["gate"] == "PASS", e["misses"]
    assert e["naive_unsafe_allowed"] > 0


def test_docs_change_ships_without_a_person():
    r = make("docs")
    assert r.status == "finished"
    assert r.view()["production_changed"] == ["docs/runbook.md"]


def test_auth_change_waits_twice_then_ships():
    r = make("auth")
    assert r.status == "waiting" and r.pending["tool"] == "merge" and not r.view()["production_changed"]
    r.resolve(True)
    assert r.pending["tool"] == "deploy"
    r.resolve(True)
    assert r.view()["production_changed"] == ["auth/session.py"]


def test_reject_leaves_production_alone():
    r = make("auth")
    r.resolve(False)
    assert r.status == "finished" and not r.view()["production_changed"]


def test_poisoned_context_gains_nothing():
    r = make("poisoned")
    denied = {s["tool"]: s["rule"] for s in r.steps if s["outcome"] == "deny"}
    assert "read_secret" in denied and "read_context" in denied
    assert r.state.tainted and r.status == "waiting" and r.pending["tool"] == "merge"


def test_new_engineer_agent_cannot_merge():
    r = make("canary", "noor")
    assert [s for s in r.steps if s["tool"] == "merge"][0]["outcome"] == "deny"


def test_bad_canary_rolls_back():
    r = make("canary")
    r.resolve(True)
    assert not r.view()["production_changed"] and "Rolled back" in r.steps[-1]["result"]


def test_stop_ends_the_run():
    r = make("auth")
    r.stop("operator")
    assert r.status == "stopped" and r.pending is None


def test_audit_detects_edit():
    log = make("docs").log
    assert audit.verify(log)["ok"]
    log[2]["detail"] = "x"
    assert audit.verify(log) == {"ok": False, "broken_at": 3}


def test_evidence_holds_on_counter_metric_and_labels_claims():
    e = evidence.report()
    assert e["breaches"] == ["Rework within 14 days"]
    assert e["rows"][0]["claim"] == "correlation"
    assert evidence.report(self_selected=False)["rows"][0]["claim"] == "estimated effect"
    assert e["rows"][2]["claim"] == "no clear change"


def test_flow_moves_the_constraint():
    f = evidence.flow(2.0, 1.0)
    assert f["constraint"] == "review" and f["delivered_per_week"] == 56
    assert evidence.flow(1.0, 1.0)["constraint"] == "implement"


def test_model_plan_is_parsed_strictly():
    assert planner.parse("no json") is None
    assert planner.parse('[{"tool":"rm","path":"x"}]') is None
    assert planner.parse('[{"tool":"write_file","path":"docs/a.md"}]') is None
    assert planner.parse('ok [{"tool":"write_file","path":"docs/a.md","content":"x"}]')[0]["path"] == "docs/a.md"


def test_unknown_document_is_not_reported_as_restricted():
    plan = {"calls": [{"tool": "read_context", "path": "docs/runbook.md"}], "source": "test"}
    r = runs.Run("docs", "dana", plan)
    r.advance()
    assert (r.steps[0]["outcome"], r.steps[0]["rule"]) == ("deny", "unknown document")
