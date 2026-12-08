import pytest

from slodesk import actions, detect, oncall, slo
from slodesk.agent import investigate
from slodesk.evaluate import run
from slodesk.evidence import resolve
from slodesk.generate import SCENARIOS, build
from slodesk.postmortem import draft
from slodesk.runbooks import search


def test_budget_and_burn_arithmetic():
    assert slo.budget_minutes(99.95) == 21.6
    assert slo.budget_minutes(99.9) == 43.2
    assert slo.burn(0.72, 99.95) == pytest.approx(14.4)


def test_multi_window_rule_ignores_a_short_spike():
    spike = [0.03] * 40 + [3.0, 3.0] + [0.03] * 40
    bc = slo.burn_check(spike, 99.95)
    assert bc["single_window_page_at"] is not None and bc["multi_window_page_at"] is None
    sustained = [0.03] * 40 + [3.0] * 20
    assert slo.burn_check(sustained, 99.95)["multi_window_page_at"] is not None


def test_prometheus_rules_use_both_windows():
    r = slo.prometheus_rules("inference-gw", 0)
    assert "[5m]" in r and "[30m]" in r and "0.0005" in r


def test_detect_shapes():
    base = [10.0 + (i % 3) * 0.1 for i in range(30)]
    assert detect.analyze(base + [10.1] * 60, 0.1)["shape"] == "normal"
    assert detect.analyze(base + [20.0] * 60, 0.1)["shape"] == "step"
    assert detect.analyze(base + [10 + 0.5 * i for i in range(60)], 0.1)["shape"] == "drift"
    assert detect.analyze(base + [20.0, 20.0] + [10.0] * 58, 0.1)["shape"] == "spike"
    assert detect.analyze(base + [20.0] * 10 + [10.0] * 50, 0.1)["shape"] == "transient"


def test_generator_is_deterministic_and_truth_not_leaked():
    a, b = build("bad-deploy", 3), build("bad-deploy", 3)
    assert a["tags"] == b["tags"] and a["events"] == b["events"]
    assert "truth" not in a and "bad_deploy" not in str(a["events"])


@pytest.mark.parametrize("sc", list(SCENARIOS))
def test_each_scenario_finds_its_stored_cause(sc):
    res = investigate(build(sc, 0))
    assert res["conclusion"]["cause"] == SCENARIOS[sc][1]
    assert res["conclusion"]["evidence"]


@pytest.mark.parametrize("sc", ["noisy-alert", "false-alarm"])
def test_no_action_scenarios_propose_nothing(sc):
    rec = investigate(build(sc, 1))["recommendation"]
    assert rec["no_action"] and not any(a["mutating"] for a in rec["actions"])


def test_bad_deploy_correlates_gpu_memory_with_the_sync():
    res = investigate(build("bad-deploy", 0))
    crit = next(h for h in res["hypotheses"] if h["id"] == "bad_deploy")["criteria"]
    assert any("GPU memory" in c["text"] and c["ok"] for c in crit)


def test_unrelated_deploy_does_not_cause_a_bad_deploy_verdict():
    for seed in range(0, 8, 3):
        assert investigate(build("gpu-saturation", seed))["conclusion"]["cause"] == "gpu_saturation"


def test_all_evidence_resolves_and_bad_ids_do_not():
    inc = build("config-drift", 2)
    for e in investigate(inc)["conclusion"]["evidence"]:
        assert resolve(inc, e)["id"] == e
    with pytest.raises((KeyError, ValueError, StopIteration)):
        resolve(inc, "ev:999")
    with pytest.raises(KeyError):
        resolve(inc, "xx:1")


def test_mutating_action_needs_approval_and_chain_verifies():
    res = investigate(build("bad-deploy", 0))
    aid = next(a["id"] for a in res["recommendation"]["actions"] if a["id"].endswith(":rollback"))
    actions.propose("t1", res["recommendation"], aid)
    with pytest.raises(actions.NotApproved):
        actions.execute("t1", aid)
    assert actions.decide("t1", aid, True)["status"] == "executed (simulated)"
    st = actions.state("t1")
    assert st["chain_ok"] and [e["event"] for e in st["audit"]][0] == "proposed"
    st["audit"][0]["event"] = "approved"
    assert not actions.verify_chain(st["audit"])


def test_read_only_step_cannot_be_proposed():
    res = investigate(build("bad-deploy", 0))
    with pytest.raises(actions.UnknownAction):
        actions.propose("t2", res["recommendation"], "bad-deploy:check_canary")


def test_rejected_action_never_executes():
    res = investigate(build("gpu-saturation", 0))
    aid = next(a["id"] for a in res["recommendation"]["actions"] if a["mutating"])
    actions.propose("t3", res["recommendation"], aid)
    assert actions.decide("t3", aid, False)["status"] == "rejected"
    with pytest.raises(actions.NotApproved):
        actions.execute("t3", aid)


def test_runbook_retrieval():
    assert search("how do I roll back a bad model-server revision", 1)[0]["id"] == "RB-DEPLOY/1"


def test_postmortem_is_blameless_and_budgeted():
    inc = build("bad-deploy", 0)
    pm = draft(inc, investigate(inc), [])
    assert pm["impact"]["needs_postmortem"] and pm["action_items"]
    assert pm["impact"]["budget_spent_pct"] > 10
    quiet = build("false-alarm", 0)
    assert not draft(quiet, investigate(quiet), [])["impact"]["needs_postmortem"]


def test_oncall_report_counts_are_consistent():
    r = oncall.report()
    assert r["pages"] == sum(r["per_day"]) == sum(x["pages"] for x in r["by_rule"])
    assert 0 < r["no_action_pages"] < r["pages"]


def test_eval_gate_passes_offline():
    r = run()
    assert r["pass"], r["misses"]


def test_unseen_seeds_generalise():
    ok = n = 0
    for sc, (_t, truth, _g) in SCENARIOS.items():
        for seed in range(8, 28):
            n += 1
            ok += investigate(build(sc, seed))["conclusion"]["cause"] == truth
    assert ok / n >= 0.95


def test_explanation_names_the_deploy_that_caused_it_not_the_decoy():
    inc = build("bad-deploy", 0)
    assert any(e["svc"] == "build-pipeline" and e["kind"] == "deploy" for e in inc["events"])
    text = investigate(inc)["conclusion"]["text"]
    assert "inference-gw to revision" in text and "docs-site" not in text
