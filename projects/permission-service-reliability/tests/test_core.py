import pytest

from permrel import actions, agent, explain, llm, runbooks, slo, telemetry

INC = telemetry.seeded()


def inv(key):
    return agent.investigate(INC[key])


@pytest.mark.parametrize("key", telemetry.CLASSES)
def test_seeded_incident_gets_its_stored_root_cause(key):
    assert inv(key)["root_cause"] == key


def test_telemetry_is_deterministic():
    a = telemetry.build("x", "saturation", seed=5)
    b = telemetry.build("x", "saturation", seed=5)
    assert a.series == b.series and a.alert == b.alert


def test_only_one_hypothesis_confirmed_on_seeded_incidents():
    for key in INC:
        assert sum(s["confirmed"] for s in inv(key)["steps"]) == 1


def test_false_alarm_is_no_action_with_no_mutating_step():
    r = inv("false_alarm")
    assert r["verdict"] == "no_action" and not any(x["mutating"] for x in r["recommendations"])
    assert r["slo"]["budget_used_pct"] == 0


def test_noisy_alert_tunes_the_alert_instead_of_paging():
    r = inv("noisy_alert")
    assert r["verdict"] == "tune_alert" and r["recommendations"][0]["action"] == "tune_alert"
    assert not r["slo"]["pages"]


def test_every_cited_evidence_id_resolves_and_has_a_query():
    for key in INC:
        r = inv(key)
        ids = {e["id"]: e for e in r["evidence"]}
        assert r["cites"] and set(r["cites"]) <= set(ids)
        assert all(ids[i]["query"] and ids[i]["summary"] for i in r["cites"])
        for s in r["steps"]:
            assert all(c["ev"] in ids for c in s["checks"])


def test_deploy_in_another_region_does_not_implicate_the_deploy():
    inc = telemetry.build("c", "config_drift", seed=3, confound="other")
    assert agent.investigate(inc)["root_cause"] == "config_drift"
    inc = telemetry.build("c", "config_drift", seed=3, confound="same")
    assert agent.investigate(inc)["root_cause"] == "config_drift"


def test_weak_evidence_escalates_instead_of_guessing():
    weak = telemetry.build("w", "saturation", seed=901, scale=0.5)
    r = agent.investigate(weak)
    assert r["root_cause"] is None and r["verdict"] == "escalate" and r["recommendations"] == []


def test_runbook_retrieval_returns_the_relevant_section_first():
    top = runbooks.INDEX.search("deploy rollout dispatch cache hit ratio dropped p99 latency", 3)[0]
    assert top["id"] == "RB-01"
    assert runbooks.INDEX.search("zzzz qqqq") == []


def test_burn_rate_and_budget_arithmetic():
    assert pytest.approx(21.6) == slo.BUDGET_MINUTES_30D
    s = inv("dependency_failure")["slo"]
    assert s["pages"] and s["burn_5m"] > 14.4 and s["budget_used_pct"] > 0
    assert not inv("bad_deploy")["slo"]["pages"]


def test_prometheus_rules_cover_both_burn_windows_and_latency():
    r = slo.prometheus_rules()
    for needle in ("CheckErrorBudgetFastBurn", "CheckErrorBudgetSlowBurn", "CheckLatencyP99High", "14.4 * 0.0005", "6 * 0.0005"):
        assert needle in r
    assert r.count("- record:") == 3


def test_precheck_blocks_a_scale_up_on_a_degraded_datastore():
    p = actions.propose(INC["dependency_failure"], "scale_capacity")
    assert p["blocked"] and "x baseline" in next(c["text"] for c in p["checks"] if not c["ok"])


def test_precheck_blocks_rollback_when_no_deploy_is_implicated():
    assert actions.propose(INC["saturation"], "rollback_deploy")["blocked"]
    assert not actions.propose(INC["bad_deploy"], "rollback_deploy")["blocked"]


def test_right_action_recovers_and_wrong_action_does_not():
    ok = actions.execute(INC["bad_deploy"], "rollback_deploy")
    assert ok["effect"] == "recovered" and ok["after"] < 30 < ok["before"]
    bad = actions.execute(INC["bad_deploy"], "reapply_config")
    assert bad["effect"] == "no_recovery" and bad["after"] == bad["before"]


def test_number_validator_rejects_invented_figures(monkeypatch):
    r = inv("bad_deploy")
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply("Latency is up 731 percent.", "free", "hosted"))
    out = explain.summarize(r, True)
    assert out["text"] == explain.fallback(r) and "validator" in out["source"]
    f = explain.facts(r)
    good = "The rollout at 15:08Z cut the cache hit ratio; roll back."
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply(good, "free", "hosted"))
    assert explain.summarize(r, True)["text"] == good
    assert "Alert" in f


def test_offline_label_when_gateway_is_off(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    out = explain.summarize(inv("bad_deploy"), True)
    assert out["source"].startswith("offline rules")
