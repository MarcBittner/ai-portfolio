import json

import pytest

from provider_onboarding.checks import probe_context, run_suite
from provider_onboarding.sim import QUIRKS, SimProvider, SpecError, parse_spec
from provider_onboarding.targets import HttpTarget, SimTarget, identity
from provider_onboarding.workbench import CANDIDATE_SPEC, build_report

BASE = {"name": "t", "models": ["m/x"], "ctx_declared": 8192, "price_in": 1, "price_out": 2,
        "latency_ms": 100, "quality": 0.9,
        "declared": {"streaming": True, "tools": True, "reasoning": True, "caching": True}}


def report(**over):
    spec = parse_spec({**BASE, **over})
    return build_report(spec, SimTarget(SimProvider(spec)))


def by_id(rep):
    return {c["id"]: c for c in rep["checks"]}


def test_clean_provider_passes_everything_natively():
    r = report()
    assert r["ready"] and r["fixes"] == []
    assert {c["final"] for c in r["checks"]} <= {"pass"}
    assert set(r["caps"].values()) == {"native"}


EXPECT_FIX = {
    "tool_args_object": "tools.args_json", "no_done": "stream.done",
    "reasoning_field": "reasoning.field", "finish_end_turn": "chat.finish_reason",
    "usage_missing_total": "chat.usage_total", "no_usage": "chat.usage",
    "error_flat": "error.shape", "cache_field": "cache.usage",
}


@pytest.mark.parametrize("quirk,check", EXPECT_FIX.items())
def test_each_quirk_is_detected_and_fixed_by_the_adapter(quirk, check):
    declared = {"streaming": True, "tools": True} if quirk == "no_usage" else BASE["declared"]
    r = report(quirks=[quirk], declared=declared)
    c = by_id(r)[check]
    assert c["status"] == "fail" and c["final"] == "fixed", c
    assert quirk in r["fixes"] and r["ready"]
    others = [x["id"] for x in r["checks"] if x["id"] != check and x["final"] == "fail"]
    assert others == []


def test_every_quirk_has_a_detector_or_is_the_blocker_case():
    assert set(QUIRKS) == set(EXPECT_FIX) | {"ctx_overstated", "tools_ignored"}


def test_overstated_context_is_found_by_probe_and_corrected():
    r = report(ctx_declared=100_000, ctx_actual=12_345, quirks=["ctx_overstated"])
    c = by_id(r)["context.limit"]
    assert c["status"] == "fail" and c["final"] == "fixed"
    assert abs(r["corrected"]["ctx_declared"] - 12_345) <= 100_000 // 2000
    assert r["spec"]["ctx_declared"] == 100_000


def test_probe_context_exact_for_honest_provider():
    spec = parse_spec(BASE)
    assert probe_context(SimTarget(SimProvider(spec)), "m/x", 8192) == 8192


def test_ignored_tools_is_an_unfixable_blocker():
    r = report(quirks=["tools_ignored"])
    assert not r["ready"] and r["blockers"] == ["tools.call"]
    assert r["caps"]["tools"] == "broken"


def test_undeclared_capabilities_are_skipped_not_failed():
    r = report(declared={})
    assert by_id(r)["stream.sse"]["final"] == "n/a" and r["ready"]
    assert r["caps"]["tools"] == "not declared"


def test_default_candidate_needs_eight_fixes_and_is_ready():
    spec = parse_spec(CANDIDATE_SPEC)
    r = build_report(spec, SimTarget(SimProvider(spec)))
    assert r["ready"] and len(r["fixes"]) == 8
    assert r["baseline"] >= 0.5 and r["corrected"]["ctx_declared"] < spec.ctx_declared


def test_openai_round_trip_contract_after_adapter():
    spec = parse_spec({**BASE, "quirks": list(set(EXPECT_FIX) - {"no_usage"})})
    rep = build_report(spec, SimTarget(SimProvider(spec)))
    from provider_onboarding.targets import Adapter
    ad = Adapter(SimTarget(SimProvider(spec)), frozenset(rep["fixes"]) - {"ctx_overstated"})
    s, b, _ = ad.chat({"model": "m/x", "messages": [{"role": "user", "content": "hi"}]})
    assert s == 200 and b["object"] == "chat.completion" and b["choices"][0]["finish_reason"] == "stop"
    u = b["usage"]
    assert u["total_tokens"] == u["prompt_tokens"] + u["completion_tokens"]
    s, lines, _ = ad.stream({"model": "m/x", "messages": [{"role": "user", "content": "hi there"}]})
    assert lines[-1] == "data: [DONE]" and json.loads(lines[0][6:])["object"] == "chat.completion.chunk"


@pytest.mark.parametrize("bad,msg", [
    ("not json", "valid JSON"), ('{"name": "a b"}', "name"),
    (json.dumps({**BASE, "quirks": ["nope"]}), "unknown quirks"),
    (json.dumps({**BASE, "quality": 3}), "quality"),
    (json.dumps({**BASE, "embargo": ["other"]}), "embargo"),
    (json.dumps({**BASE, "declared": {"voice": True}}), "declared"),
])
def test_spec_validation(bad, msg):
    with pytest.raises(SpecError, match=msg):
        parse_spec(bad)


def test_live_http_gateway_target_reports_honestly(gateway):
    url, handler = gateway
    spec = parse_spec({**BASE, "name": "commons", "ctx_declared": 4096, "declared": {
        "streaming": True, "tools": True}})
    r = build_report(spec, HttpTarget("commons", url), "tester")
    c = by_id(r)
    assert c["chat.shape"]["final"] == "pass"
    assert c["chat.id"]["final"] == "fixed" and c["chat.usage"]["final"] == "fixed"
    assert c["error.shape"]["final"] == "fixed"
    assert c["stream.sse"]["final"] == "fixed" and c["stream.done"]["final"] == "fixed"
    assert c["tools.call"]["final"] == "fail" and not r["ready"]
    assert c["context.limit"]["final"] == "n/a" and r["baseline"] is None


def test_unreachable_target_is_inconclusive_not_failed():
    spec = parse_spec({**BASE, "declared": {"streaming": True}})
    res = run_suite(identity(HttpTarget("x", "http://127.0.0.1:9", timeout=1)), spec)
    st = {r.id: r.status for r in res}
    assert st["chat.shape"] == "inconclusive" and st["stream.sse"] == "inconclusive"
