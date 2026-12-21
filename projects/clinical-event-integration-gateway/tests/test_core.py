from event_gateway import cloud, gateway, orchestrate, signing


def summ(mode, **kw):
    ev = gateway.make_events(12, 2, 1)
    return gateway.run(ev, mode, **kw).summary(len(ev))


def test_signature_roundtrip_and_forgery_rejected():
    s = signing.sign("k", 100, "{}")
    assert signing.verify("k", s, "{}", 100)[0]
    assert not signing.verify("other", s, "{}", 100)[0]
    assert not signing.verify("k", s, "{}", 1000)[0]


def test_healthy_drops_duplicates_and_forgery():
    s = summ("healthy")
    assert (s["applied"], s["duplicates_dropped"], s["rejected"], s["dead_lettered"]) == (12, 2, 1, 0)


def test_flaky_recovers_through_retries_with_higher_tail_latency():
    s = summ("flaky")
    assert s["applied"] == 12 and s["dead_lettered"] == 0 and s["p95_ms"] > 10 * s["p50_ms"]


def test_dedupe_off_double_processes_resent_events():
    ev = gateway.make_events(4, 2, 0)
    assert gateway.run(ev, "healthy", idempotent=False).summary(6)["double_applied"] == 2


def test_outage_trips_breaker_and_bounds_latency():
    ev = gateway.make_events(12, 0, 0)
    on = gateway.run(ev, "outage").summary(12)
    off = gateway.run(ev, "outage", breaker=False).summary(12)
    assert on["breaker_opened"] >= 1 and on["mean_ms"] < off["mean_ms"] and on["dead_lettered"] == off["dead_lettered"] == 12


def test_slow_crm_writes_twice_without_idempotency_key():
    assert summ("slow")["double_applied"] >= 1
    assert summ("slow", idem_key=True)["double_applied"] == 0


def test_cloud_plan_phi_adds_private_networking_cost():
    with_phi = cloud.compare(50, 500, True, 1)
    no_phi = cloud.compare(50, 500, False, 1)
    assert with_phi[0]["monthly_usd"]["total"] > no_phi[0]["monthly_usd"]["total"]
    assert any("mTLS" in n for n in with_phi[0]["notes"])
    assert cloud.plan("aws", 50, 500, True, 1)["monthly_usd"]["nat"] > 0


def test_prompt_v2_beats_v1_and_never_misses_urgent():
    e = orchestrate.evaluate()
    assert e["v2"]["accuracy"] > e["v1"]["accuracy"]
    assert e["v1"]["urgent_missed"] > 0 and e["v2"]["urgent_missed"] == 0


def test_phi_redacted_and_urgent_never_auto_answered():
    r = orchestrate.handle("v2", "I am Jane Roe, jane@mail.test, please move my visit")
    assert "jane@mail.test" not in r["redacted"] and r["removed"] == 2 and r["action"] == "auto_reply"
    u = orchestrate.handle("v2", "chest pain since morning")
    assert u["reply"] is None and u["action"] == "escalate_to_nurse_line"
