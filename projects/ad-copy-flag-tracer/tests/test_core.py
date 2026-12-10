from adtrace import llm, reviews
from adtrace.data import CASES, SAMPLES
from adtrace.evaluate import CANDIDATES, gate, score
from adtrace.rules import RULES, check, route


def rules_for(sample: str) -> list[str]:
    s = SAMPLES[sample]
    return [f["rule"] for f in check(s["text"], s["industry"])]


def test_samples_flag_expected_rules():
    assert rules_for("card") == ["GEN-GUAR", "FIN-APR", "FIN-FEE", "GEN-SUPER"]
    assert rules_for("fares") == ["TRV-PRICE", "GEN-COMP"]
    assert rules_for("shots") == ["CPG-CLIN", "CPG-HEALTH", "GEN-GUAR"]


def test_requirement_anywhere_in_ad_clears_flag():
    assert check("Fly to Austin from $89.", "travel")
    assert not check("Fly to Austin from $89. Taxes and fees included.", "travel")


def test_rules_scoped_to_industry():
    assert not check("This tea cures headaches.", "fintech")
    assert [f["rule"] for f in check("This tea cures headaches.", "consumer")] == ["CPG-HEALTH"]


def test_router_explains_skips():
    r = {x["agent"]: x for x in route("Made with whole oats.", "consumer")}
    assert r["claims"]["runs"] and not r["health"]["runs"] and not r["disclosure"]["runs"]
    assert "no health rules" in {x["agent"]: x for x in route("cures", "travel")}["health"]["why"]


def test_production_baseline_numbers():
    rows = score(RULES)["rows"]
    assert all(r["recall"] == 1.0 for r in rows.values())
    assert rows["GEN-GUAR"]["false_alarms"] == ["Guaranteed delivery in two days."]
    assert len(CASES) == 28


def test_gate_blocks_regressions_and_ships_fix():
    assert gate("health-narrow")["blocked_by"] == ["CPG-HEALTH"]
    assert gate("apr-v1")["blocked_by"] == ["FIN-APR"]
    fix = gate("shipping-exempt")
    assert fix["decision"] == "ship"
    assert next(r for r in fix["rows"] if r["rule"] == "GEN-GUAR")["fixed"] == ["Guaranteed delivery in two days."]
    assert set(CANDIDATES) == {"health-narrow", "apr-v1", "shipping-exempt"}


def test_flag_trace_and_feedback_become_precedent_and_case():
    s = SAMPLES["shots"]
    review = reviews.create(s["title"], s["industry"], s["text"], ws="t1")
    guar = next(f for f in review["flags"] if f["rule"] == "GEN-GUAR")
    assert guar["precedent"]["verdict"] == "dismissed"
    assert guar["source"] == "Advertising policy 2.1" and "THEN flag" in guar["logic"]
    reviews.decide(review["id"], guar["id"], "upheld", "", "t1")
    assert score(RULES, reviews.feedback("t1"))["feedback_cases"] == 1
    again = reviews.create(s["title"], s["industry"], s["text"], ws="t1")
    assert next(f for f in again["flags"] if f["rule"] == "GEN-GUAR")["precedent"]["mine"]
    assert gate("shipping-exempt", reviews.feedback("t1"))["blocked_by"] == ["GEN-GUAR"]
    assert reviews.feedback("other") == []


def test_offline_translation_tested_on_examples():
    out = llm.translate('If an ad mentions a "free trial", it must also say "cancel anytime".',
                        "Start your free trial today.", "Start your free trial today. Cancel anytime.", "offline")
    assert out["accepted"] and out["when"] == ["free trial"] and out["requires"] == ["cancel anytime"]
    bad = llm.translate('If an ad mentions a "free trial", it must also say "cancel anytime".',
                        "Start today.", "Start your free trial today.", "offline")
    assert not bad["accepted"]
    assert "quoted" in llm.translate("Ads about cashback must say limits apply.", "a b", "c d", "offline")["error"]


def test_model_output_grounded_in_rule_text(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.invalid")
    reply = '{"when": ["cashback", "rewards"], "requires": ["limits apply"]}'
    monkeypatch.setattr(llm, "_call", lambda *_: {"choices": [{"message": {"content": reply}}], "x_tier": "fallback"})
    out = llm.translate("Ads that talk about cashback have to say that limits apply.",
                        "Earn 5% cashback.", "Earn 5% cashback, limits apply.", "model")
    assert out["when"] == ["cashback"] and out["dropped"] == ["rewards"] and out["accepted"]
    assert "fallback" in out["note"]


def test_model_unconfigured(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert "No model gateway" in llm.translate("x must y z", "a b", "c d", "model")["error"]
