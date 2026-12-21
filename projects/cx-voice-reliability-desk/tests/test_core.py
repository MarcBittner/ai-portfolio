from cxr import llm, model, plan


def test_mos_falls_with_loss_and_delay():
    assert model.mos(40, 0) > 4.3
    assert model.mos(40, 0) > model.mos(40, 4.5) > model.mos(260, 4.5)


def test_memory_leak_breaches_journeys_and_drain_alone_overloads():
    s = model.fleet()
    before = model.observe(s, "sbc-memory-leak")
    east = before["us-east"]
    assert east["voice"]["mos"] < model.SLO["mos"] and east["voice"]["sip_5xx_pct"] > model.SLO["sip_5xx_pct"]
    assert east["voice"]["ice_fail_pct"] > model.SLO["ice_fail_pct"]
    assert east["messaging"]["fail_pct"] > model.SLO["msg_fail_pct"]
    assert east["ai_agent"]["success_pct"] < model.SLO["ai_success_pct"]
    drain = next(o for o in plan.evaluate(s, "sbc-memory-leak") if o["id"] == "drain-bad-nodes")
    assert not drain["gate"]["allowed"] and drain["peak_util_pct"] > model.SLO["util_pct"] and drain["breaches_after"]


def test_recommendation_is_the_cheapest_option_that_clears_inside_the_gate():
    for inc, want in (("sbc-memory-leak", "drain-and-shift"), ("turn-relay-saturation", "drain-bad-nodes"), ("lb-health-flap", "hold")):
        s = model.fleet()
        assert plan.recommend(plan.evaluate(s, inc), model.observe(s, inc)) == want


def test_blocked_options_drop_calls():
    res = {o["id"]: o for o in plan.evaluate(model.fleet(), "sbc-memory-leak")}
    assert not res["restart-nodes"]["gate"]["allowed"] and res["restart-nodes"]["dropped_calls"] == 180
    assert not res["kill-region"]["gate"]["allowed"]
    assert not res["shift-region"]["cleared"]


def test_healthy_incident_is_held():
    s = model.fleet()
    assert not model.breaches(model.observe(s, "lb-health-flap"))
    assert plan.recommend(plan.evaluate(s, "lb-health-flap"), model.observe(s, "lb-health-flap")) == "hold"


def test_vendor_commands_per_region():
    s = model.fleet()
    opt = next(o for o in plan.evaluate(s, "sbc-memory-leak") if o["id"] == "drain-and-shift")
    cfg = plan.vendor_config("us-east", opt)
    assert cfg["vendor"] == "F5 BIG-IP" and any("session user-disabled" in c for c in cfg["commands"]) and cfg["reversible"]
    cfg = plan.vendor_config("us-west", opt)
    assert cfg["vendor"] == "Citrix ADC" and "disable serviceGroup" in cfg["commands"][0]
    cfg = plan.vendor_config("eu-west", next(o for o in plan.evaluate(s, "turn-relay-saturation") if o["id"] == "drain-bad-nodes"))
    assert cfg["vendor"] == "Fortinet FortiGate" and "set status standby" in cfg["commands"][0]


def test_usage_mix_sums_to_load_per_region():
    before = model.observe(model.fleet(), "turn-relay-saturation")
    for o in before.values():
        assert sum(o["usage"].values()) == o["load"] and o["usage"]["ai"] > 0
    u = model.usage(before)
    assert u["total"] == sum(u["sessions"].values()) and u["sessions"]["ai"] > 0
    assert abs(sum(u["share_pct"].values()) - 100.0) < 0.2


def test_dependency_map_flags_spofs_and_drill_shows_blast_radius():
    deps = model.dependencies()
    assert set(deps["spofs"]) == {"session-store", "dns-gslb"}
    holds = model.drill("sip-core")
    assert holds["status"] == "holds" and holds["blast_radius"]["regions"] == []
    fails = model.drill("session-store")
    assert fails["status"] == "fails" and fails["blast_radius"]["regions"] == ["us-east", "us-west", "eu-west"]
    assert "ai_agent" in fails["blast_radius"]["journeys"]
    assert model.drill("nope") is None


def test_grounding_rejects_invented_numbers_and_apply_claims():
    facts = "drops 0 live calls and peak utilisation is 80 percent"
    assert llm.grounded("Peak is 80 percent.", facts)
    assert not llm.grounded("Peak is 99 percent.", facts)
    assert not llm.grounded("The change has been done.", facts)
