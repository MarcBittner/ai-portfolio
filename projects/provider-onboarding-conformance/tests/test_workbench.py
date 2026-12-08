import json

import pytest

from provider_onboarding.workbench import CANDIDATE_SPEC, CHAT_MODEL, FRONTIER, REAL_MODEL, make


@pytest.fixture(scope="module")
def seeded():
    return make("")


def fresh():
    return make("")


def req(w, **kw):
    return w.request({"model": CHAT_MODEL, "prompt": "hello there", "sort": "balanced", **kw}, "v")


def test_seed_fleet_is_adapted_and_live():
    w = fresh()
    assert {e.state for e in w.eps.values()} == {"live"}
    assert w.eps["quanta"].fixes == {"tool_args_object", "no_done"}
    assert w.eps["helix"].caps["reasoning"] and not w.eps["pylon"].caps["tools"]


def test_fallback_engages_on_injected_failure_and_is_logged():
    w = fresh()
    first = req(w)
    assert first["served_by"] == first["ranked_first"] and len(first["attempts"]) == 1
    w.fault(first["ranked_first"], "outage")
    again = req(w)
    assert again["ranked_first"] == first["ranked_first"]
    assert again["served_by"] != first["ranked_first"] and again["served_by"]
    assert [a["status"] for a in again["attempts"]] == [503, 200]
    assert w.analytics()["fallbacks"] == 1


def test_lifecycle_hides_after_two_bad_ticks_and_restores():
    w = fresh()
    w.fault("quanta", "degraded")
    assert w.tick() == [] and w.eps["quanta"].state == "live"
    ev = w.tick()
    assert [e["kind"] for e in ev] == ["hidden"] and "benchmark" in ev[0]["reason"]
    assert "def test_quanta_keeps_benchmark_quality" in ev[0]["test"]
    assert req(w, sort="price")["served_by"] != "quanta"
    w.fault("quanta", "none")
    w.tick()
    assert w.eps["quanta"].state == "restoring"
    assert [e["kind"] for e in w.tick()] == ["restored"] and w.eps["quanta"].state == "live"


def test_outage_hides_and_writes_health_regression_test():
    w = fresh()
    w.fault("pylon", "outage")
    w.tick()
    ev = w.tick()
    assert ev[0]["kind"] == "hidden" and "HTTP 503" in ev[0]["reason"]
    assert "answers_health_probe" in ev[0]["test"]


def test_policy_block_happens_before_any_provider_call():
    w = fresh()
    for ep in w.eps.values():
        ep.target.provider.fault = "outage"
    r = req(w, prompt="my key is sk-live-abcdef0123456789abcd")
    assert not r["policy"]["allowed"] and r["attempts"] == [] and r["served_by"] is None


def test_decision_replay_reproduces_choice_after_fleet_changes():
    w = fresh()
    r = req(w, sort="quality")
    w.fault(r["ranked_first"], "degraded")
    w.tick()
    w.tick()
    rp = w.replay(r["id"])
    assert rp["match"] and rp["policy_match"] and rp["replayed_first"] == r["ranked_first"]
    assert req(w, sort="quality")["ranked_first"] != r["ranked_first"]


def test_savings_analytics_match_recorded_costs():
    w = fresh()
    for sort in ("price", "balanced", "quality", "latency"):
        req(w, sort=sort)
    req(w, prompt="key sk-live-abcdef0123456789abcd")
    a = w.analytics()
    served = [e for e in w.log if e["served_by"]]
    assert a["cost"] == pytest.approx(sum(e["cost"] for e in served))
    assert a["baseline_cost"] == pytest.approx(sum(e["baseline_cost"] for e in served))
    assert a["savings"] == pytest.approx(a["baseline_cost"] - a["cost"], abs=1e-9)
    assert a["blocked"] == 1 and sum(d["requests"] for d in a["by_endpoint"].values()) == len(served)
    for e in served:
        u = e["usage"]
        spec = w.eps[e["served_by"]].spec
        assert e["cost"] == pytest.approx(
            (u["prompt_tokens"] * spec.price_in + u["completion_tokens"] * spec.price_out) / 1e6, abs=1e-8)
    assert a["savings"] >= 0


def test_go_live_is_gated_and_embargo_applies():
    w = fresh()
    with pytest.raises(LookupError):
        w.go_live()
    spec = {**CANDIDATE_SPEC, "quirks": CANDIDATE_SPEC["quirks"] + ["tools_ignored"]}
    w.onboard(json.dumps(spec))
    with pytest.raises(PermissionError, match="tools.call"):
        w.go_live()
    assert "stratus" not in w.eps
    assert not req(w, model=FRONTIER)["policy"]["allowed"]

    w.onboard(json.dumps(CANDIDATE_SPEC))
    w.go_live()
    assert w.eps["stratus"].state == "live" and w.eps["stratus"].caps["tools"]
    blocked = req(w, model=FRONTIER, sort="quality")
    assert blocked["policy"]["rule"] == "embargo-preview-only" and blocked["attempts"] == []
    ok = req(w, model=FRONTIER, sort="quality", api_key="pk-partner-preview")
    assert ok["served_by"] == "stratus"


def test_real_gateway_endpoint_serves_and_labels_the_tier(gateway):
    url, _ = gateway
    w = make(url)
    r = w.request({"model": REAL_MODEL, "prompt": "why fall back?"}, "v")
    assert r["served_by"] == "commons" and r["cost"] == 0
    assert r["label"] == "fallback: small CPU model" and r["usage"]["estimated"]


def test_real_gateway_down_is_a_logged_failed_attempt():
    w = make("http://127.0.0.1:9")
    r = w.request({"model": REAL_MODEL, "prompt": "hi"}, "v")
    assert r["served_by"] is None and r["attempts"][0]["status"] == 0


def test_failed_real_attempt_keeps_the_gateway_message(gateway):
    url, handler = gateway
    import json as _j
    orig = handler._send

    def busy(self, code, obj):
        orig(self, 429, {"error": {"message": "small fallback model is busy", "limit": "busy"}})
    handler._send = busy
    try:
        r = make(url).request({"model": REAL_MODEL, "prompt": "hi"}, "v")
    finally:
        handler._send = orig
    assert r["served_by"] is None and r["attempts"][0]["status"] == 429
    assert "busy" in r["attempts"][0]["error"] and _j.dumps(r)
