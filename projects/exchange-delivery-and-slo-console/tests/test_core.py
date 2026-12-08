import pytest

from exdelivery import actions, agent, evaluate, llm, planreview, postmortem, rollout, tools
from exdelivery.runbooks import INDEX
from exdelivery.telemetry import CLASSES, SEED_COUNT, build, get


def test_scenarios_are_deterministic():
    assert build("bad_deploy", 2).series == build("bad_deploy", 2).series
    assert build("bad_deploy", 2).series != build("bad_deploy", 3).series


def test_get_rejects_unknown():
    for bad in ("nope-1", "bad_deploy-0", "bad_deploy-99", "bad_deploy"):
        with pytest.raises(KeyError):
            get(bad)


@pytest.mark.parametrize("cls", CLASSES)
def test_root_cause_per_class(cls):
    for n in range(1, SEED_COUNT + 1):
        c = agent.investigate(build(cls, n))["conclusion"]
        assert c["root_cause"] == (cls if cls != "unknown_slowdown" else None)


def test_false_alarm_is_no_action():
    s = build("false_alarm", 1)
    inv = agent.investigate(s)
    assert inv["conclusion"]["verdict"] == "no_action"
    assert actions.propose(s, inv["conclusion"]["root_cause"]) == []


def test_unknown_is_inconclusive_with_no_actions():
    s = build("unknown_slowdown", 1)
    inv = agent.investigate(s)
    assert inv["conclusion"]["verdict"] == "inconclusive"
    assert inv["runbook"] is None and actions.propose(s, None) == []


def test_decoy_deploy_does_not_explain_saturation():
    s = build("saturation", 1)
    assert tools.deploys(s)["deploys"], "scenario must contain a routine deploy as a decoy"
    assert agent.investigate(s)["conclusion"]["root_cause"] == "saturation"


def test_every_evidence_id_resolves():
    for cls in CLASSES:
        s = build(cls, 1)
        inv = agent.investigate(s)
        for st in inv["steps"]:
            assert tools.resolve(s, st["evidence"])["summary"] == st["summary"]
    with pytest.raises(KeyError):
        tools.resolve(build("bad_deploy", 1), "metric:nonsense")


def test_runbook_search_ranks_the_matching_doc():
    top = INDEX.search("terraform plan drift max_replicas autoscaler manual change")[0]
    assert top["doc"] == "rb-config-drift"
    assert INDEX.search("zzzz") == []


def test_approval_gate_and_audit_chain():
    s = build("bad_deploy", 1)
    act = actions.propose(s, "bad_deploy")[0]
    assert act["requires_approval"]
    led = actions.Ledger()
    for who in ("", " ", "a"):
        with pytest.raises(actions.ApprovalError):
            led.decide("x", act, "approve", who)
    assert led.status("x", act["id"]) == "proposed" and led.audit("x") == []
    e1 = led.decide("x", act, "approve", "on-call lead")
    assert e1["result"].startswith("executed") and e1["prev"] == "0" * 16
    with pytest.raises(actions.ApprovalError):
        led.decide("x", act, "approve", "on-call lead")
    other = led.decide("y", act, "reject", "someone")
    assert other["seq"] == 1 and led.status("x", act["id"]) != led.status("y", act["id"])


def test_audit_chain_links():
    led = actions.Ledger()
    a = actions.propose(build("bad_deploy", 1), "bad_deploy")[0]
    b = actions.propose(build("saturation", 1), "saturation")[0]
    e1, e2 = led.decide("s", a, "approve", "lead"), led.decide("s", b, "reject", "lead")
    assert e2["prev"] == e1["hash"] and e1["hash"] != e2["hash"]


def test_rollout_stages_catch_what_one_percent_misses():
    r = rollout.run("latency-regression")
    assert [s["decision"] for s in r["stages"]] == ["promote", "rollback"] and r["rolled_back_at"] == "5%"
    assert r["exposed_orders"] < r["all_at_once_orders"] and r["exposure_saved_pct"] > 90
    late = rollout.run("load-dependent-errors")
    assert late["rolled_back_at"] == "25%" and len(late["stages"]) == 3


def test_clean_release_is_promoted_and_blue_green_exposes_nothing():
    clean = rollout.run("clean-release")
    assert clean["outcome"] == "promoted" and len(clean["stages"]) == 5
    bg = rollout.run("bluegreen-shadow-mismatch")
    assert bg["outcome"] == "rolled_back" and bg["exposed_orders"] == 0


def test_plan_review_verdicts():
    assert planreview.review("scale-edge-nodes")["verdict"] == "pass"
    risky = planreview.review("tidy-networking")
    assert risky["verdict"] == "block"
    assert {f["rule"] for f in risky["findings"]} >= {"stateful-destroy", "open-ingress", "iam-wildcard", "protection-off"}


def test_postmortem_needed_only_for_actionable_incidents():
    ok = postmortem.draft(build("bad_deploy", 1), agent.investigate(build("bad_deploy", 1)), "Roll back")
    assert ok["needed"] and ok["blameless_checked"] and ok["impact"]["minutes_over_slo"] > 0 and ok["action_items"]
    assert any("approver" in t["text"] for t in ok["timeline"])
    fa = postmortem.draft(build("false_alarm", 1), agent.investigate(build("false_alarm", 1)))
    assert not fa["needed"]


def test_blameless_filter():
    assert not postmortem.blameless("the careless engineer pushed it")
    assert not postmortem.blameless("It was Sam's mistake")
    assert postmortem.blameless("The pipeline lacked a latency gate.")


def test_llm_grounding_rejects_new_numbers_and_blame():
    facts = "p99 22 ms against 17 ms"
    assert llm.grounded("p99 was 22 ms, baseline 17 ms", facts)
    assert not llm.grounded("p99 was 77 ms", facts)
    assert not llm.grounded("it was careless", facts)


def test_narrate_falls_back_when_gateway_down(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    n = llm.narrate("facts 1", "template 1")
    assert n.text == "template 1" and n.tier == "offline" and "unreachable" in n.label
    monkeypatch.delenv("LLM_GATEWAY_URL")
    assert llm.narrate("f", "t").label.startswith("deterministic")


def test_eval_passes_and_fails_on_broken_key(monkeypatch):
    assert evaluate.run()["passed"]
    broken = dict(evaluate.TRUTH, saturation="bad_deploy")
    monkeypatch.setattr(evaluate, "TRUTH", broken)
    res = evaluate.run()
    assert not res["passed"] and any("saturation" in f for f in res["failures"])
