import pytest

from feature_platform import engine
from feature_platform.data import TENANTS
from feature_platform.engine import Platform, evaluate_prompt, parse_label, parse_themes, reference_model


@pytest.fixture
def p():
    return Platform()


def test_prompt_text_drives_the_reference_model(p):
    v1, v2 = p.versions["v1"]["text"], p.versions["v2"]["text"]
    comment = "Compensation reviews are opaque and raises are tiny."
    assert reference_model(v1, comment) == "other"
    assert reference_model(v2, comment) == "pay"
    assert set(parse_themes(v2)) == {"workload", "recognition", "growth", "manager", "pay", "other"}


def test_seed_evals_are_stable():
    seed = Platform()
    assert [evaluate_prompt(seed.versions[v]["text"])["accuracy"] for v in ("v1", "v2", "v3")] == [0.5333, 1.0, 0.8333]


def test_v2_passes_and_promotes(p):
    assert p.evaluate("v2")["passed"]
    assert p.promote("v2") == {"production": "v2"}
    assert p.versions["v1"]["status"] == "retired" and p.effective_version("orchid-health") == "v2"
    assert p.effective_version("pine-logistics") == "v1"


def test_v3_blocked_for_regression_and_cost(p):
    rep = p.evaluate("v3")
    failed = {c["name"] for c in rep["checks"] if not c["pass"]}
    assert not rep["passed"] and failed == {"no theme regresses", "prompt cost"}
    with pytest.raises(PermissionError):
        p.promote("v3")
    assert p.production == "v1"


def test_promote_needs_a_current_gate_report(p):
    with pytest.raises(ValueError):
        p.promote("v2")
    p.evaluate("v2")
    edited = p.new_version(p.versions["v2"]["text"] + "\n", "whitespace")
    with pytest.raises(ValueError):
        p.promote(edited["version"])


def test_report_goes_stale_when_production_changes(p):
    p.evaluate("v2")
    p.reports["v2"]["baseline"] = "v9"
    with pytest.raises(ValueError):
        p.promote("v2")


def test_metering_cost_matches_token_price(p):
    r = p.classify("orchid-health", "My salary is below market.")
    pt, ct = r["prompt_tokens"], r["completion_tokens"]
    assert r["cost_usd"] == round((pt * engine.PRICE_IN + ct * engine.PRICE_OUT) / 1e6, 6)
    assert p.usage("orchid-health")["by_tenant"][0]["calls"] == 1


def test_budget_exhaustion_throttles_only_that_tenant(p):
    out = p.simulate(7)
    assert out["throttled"] > 0
    with pytest.raises(PermissionError):
        p.classify("delta-retail", "hello")
    assert p.classify("pine-logistics", "hello")["budget_state"] == "ok"
    usage = {r["tenant"]: r for r in p.usage()["by_tenant"]}
    assert usage["delta-retail"]["used_pct"] >= 100 and usage["delta-retail"]["throttled"] > 0
    assert usage["orchid-health"]["used_pct"] < 100


def test_prompt_change_moves_cost(p):
    p.simulate(1)
    before = p.usage()["by_version"]
    assert {r["version"] for r in before} == {"v1"}
    p.evaluate("v2")
    p.promote("v2")
    p.simulate(1)
    versions = {(r["tenant"], r["version"]) for r in p.usage()["by_version"]}
    assert ("orchid-health", "v2") in versions and ("pine-logistics", "v1") in versions


def test_live_label_is_used_and_labelled(p):
    fn = lambda prompt, c: {"text": "Theme: pay.", "tier": "fallback", "label": "small CPU model"}  # noqa: E731
    r = p.classify("orchid-health", "anything", fn)
    assert (r["label"], r["tier"]) == ("pay", "fallback")


def test_unusable_live_answer_falls_back_and_says_so(p):
    r = p.classify("orchid-health", "My salary is below market.", lambda prompt, c: {"text": "banana", "tier": "fallback", "label": "x"})
    assert r["tier"] == "offline" and "off-list" in r["tier_note"]
    assert parse_label("banana", p.versions["v2"]["text"]) is None


def test_every_tenant_has_distinct_key():
    assert len({t["key"] for t in TENANTS.values()}) == len(TENANTS)
