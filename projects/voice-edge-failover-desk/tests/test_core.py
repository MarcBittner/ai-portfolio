from vedge import llm, model, plan


def test_mos_falls_with_loss_and_delay():
    assert model.mos(40, 0) > 4.3
    assert model.mos(40, 0) > model.mos(40, 4.5) > model.mos(260, 4.5)


def test_memory_leak_breaches_and_drain_alone_overloads():
    s = model.fleet()
    before = model.observe(s, "sbc-memory-leak")
    assert before["us-east"]["mos"] < model.SLO["mos"] and before["us-east"]["sip_5xx_pct"] > model.SLO["sip_5xx_pct"]
    drain = next(o for o in plan.evaluate(s, "sbc-memory-leak") if o["id"] == "drain-bad-nodes")
    assert not drain["gate"]["allowed"] and drain["peak_util_pct"] > 85


def test_recommendation_is_the_cheapest_option_that_clears_inside_the_gate():
    for inc, want in (("sbc-memory-leak", "drain-and-shift"), ("turn-relay-saturation", "drain-bad-nodes")):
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
    cfg = plan.vendor_config("eu-west", next(o for o in plan.evaluate(s, "turn-relay-saturation") if o["id"] == "drain-bad-nodes"))
    assert cfg["vendor"] == "Fortinet FortiGate" and "set status standby" in cfg["commands"][0]


def test_grounding_rejects_invented_numbers_and_apply_claims():
    facts = "drops 0 live calls and peak utilisation is 80 percent"
    assert llm.grounded("Peak is 80 percent.", facts)
    assert not llm.grounded("Peak is 99 percent.", facts)
    assert not llm.grounded("The change has been done.", facts)
