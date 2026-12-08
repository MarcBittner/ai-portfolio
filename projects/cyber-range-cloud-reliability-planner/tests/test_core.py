import pytest

from rangerel import actions, agent, capacity, explain, llm, runbooks, slo, telemetry

INC = telemetry.seeded()


def inv(key):
    return agent.investigate(INC[key])


@pytest.mark.parametrize("key", telemetry.CLASSES)
def test_seeded_incident_gets_its_stored_root_cause(key):
    assert inv(key)["root_cause"] == key


def test_telemetry_is_deterministic():
    a = telemetry.build("x", "quota_exhausted", seed=5)
    b = telemetry.build("x", "quota_exhausted", seed=5)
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


def test_image_release_in_another_cloud_does_not_implicate_the_release():
    inc = telemetry.build("c", "config_drift", seed=3, confound="other")
    assert agent.investigate(inc)["root_cause"] == "config_drift"
    inc = telemetry.build("c", "config_drift", seed=3, confound="same")
    assert agent.investigate(inc)["root_cause"] == "config_drift"


def test_weak_evidence_escalates_instead_of_guessing():
    weak = telemetry.build("w", "quota_exhausted", seed=901, scale=0.5)
    r = agent.investigate(weak)
    assert r["root_cause"] is None and r["verdict"] == "escalate" and r["recommendations"] == []


def test_runbook_retrieval_returns_the_relevant_section_first():
    top = runbooks.INDEX.search("image release rollout warm pool hit ratio dropped spin-up time", 3)[0]
    assert top["id"] == "RB-01"
    assert runbooks.INDEX.search("zzzz qqqq") == []


def test_burn_rate_and_budget_arithmetic():
    assert pytest.approx(216.0) == slo.BUDGET_MINUTES_30D
    s = inv("provider_outage")["slo"]
    assert s["pages"] and s["burn_5m"] > 14.4 and s["budget_used_pct"] > 0
    assert not inv("bad_image")["slo"]["pages"]


def test_prometheus_rules_cover_both_burn_windows_and_latency():
    r = slo.prometheus_rules()
    for needle in ("RangeBuildFastBurn", "RangeBuildSlowBurn", "RangeSpinUpSlow", "14.4 * 0.005", "6 * 0.005"):
        assert needle in r
    assert r.count("- record:") == 3


def test_precheck_blocks_a_quota_request_while_the_provider_api_is_degraded():
    p = actions.propose(INC["provider_outage"], "raise_quota")
    assert p["blocked"] and "x baseline" in next(c["text"] for c in p["checks"] if not c["ok"])


def test_precheck_blocks_rollback_when_no_image_release_is_implicated():
    assert actions.propose(INC["quota_exhausted"], "rollback_image")["blocked"]
    assert not actions.propose(INC["bad_image"], "rollback_image")["blocked"]


def test_right_action_recovers_and_wrong_action_does_not():
    ok = actions.execute(INC["bad_image"], "rollback_image")
    assert ok["effect"] == "recovered" and ok["after"] < 15 < ok["before"]
    bad = actions.execute(INC["bad_image"], "reapply_terraform")
    assert bad["effect"] == "no_recovery" and bad["after"] == bad["before"]


def test_number_validator_rejects_invented_figures(monkeypatch):
    r = inv("bad_image")
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply("Latency is up 731 percent.", "free", "hosted"))
    out = explain.summarize(r, True)
    assert out["text"] == explain.fallback(r) and "validator" in out["source"]
    f = explain.facts(r)
    good = "The release at 15:08Z cut the warm pool hit ratio; pin the old image."
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply(good, "free", "hosted"))
    assert explain.summarize(r, True)["text"] == good
    assert "Alert" in f


def test_offline_label_when_gateway_is_off(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    out = explain.summarize(inv("bad_image"), True)
    assert out["source"].startswith("offline rules")


def test_provider_outage_blocks_quota_request_but_allows_zone_failover():
    assert actions.propose(INC["provider_outage"], "raise_quota")["blocked"]
    assert not actions.propose(INC["provider_outage"], "failover_zone")["blocked"]


def test_waste_is_priced_from_failed_builds_and_orphans():
    w = inv("quota_exhausted")["slo"]["waste"]
    assert w["failed_builds"] > 100 and w["total_usd"] == pytest.approx(w["failed_build_usd"] + w["orphan_usd"], abs=0.01)
    assert inv("false_alarm")["slo"]["waste"]["total_usd"] < w["total_usd"] / 10
    assert inv("noisy_alert")["slo"]["waste"]["orphan_usd"] > 0


def test_capacity_all_at_once_is_short_waves_fit_and_zone_loss_blocks():
    flat = capacity.readiness()
    aws = flat["clouds"][0]
    assert not flat["ready"] and aws["short_by_vcpu"] == aws["peak_vcpu_needed"] - aws["free_vcpu"] > 0
    assert sum(r["ranges"] for r in flat["clouds"]) == capacity.PLAN["ranges"]
    assert capacity.readiness(waves=True)["ready"]
    down = capacity.readiness(down_zones={"aws-us-east": 2}, waves=True)
    assert not down["ready"] and not down["clouds"][0]["ready"] and down["clouds"][1]["ready"]


def test_every_log_and_trace_is_labelled_for_a_range_build_service():
    for key, inc in INC.items():
        assert inc.logs and inc.traces and inc.traces[0]["spans"][0]["name"] == "range.build", key


def test_noisy_alert_check_uses_the_backlog_threshold_not_the_firing_alert():
    text = next(c["text"] for s in inv("bad_image")["steps"] if s["hypothesis"] == "noisy_alert" for c in s["checks"] if "threshold" in c["text"])
    assert "threshold 25" in text
