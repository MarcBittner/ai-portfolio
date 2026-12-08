from gar import account, checks, evaluate, health, llm
from gar.samples import CONFIGS


def ids(r, ok=False):
    return {f["id"] for f in r["findings"] if f["ok"] is ok}


def test_good_config_passes_everything():
    r = checks.check_config(CONFIGS["harbor-retail"])
    assert not ids(r) and checks.verdict(r["findings"])["verdict"] == "ready"


def test_literal_provider_key_and_missing_redis_found():
    r = checks.check_config(CONFIGS["summit-health"])
    assert {"provider_keys_env", "shared_limits", "team_limits"} <= ids(r)
    assert checks.verdict(r["findings"])["blockers"] == ["provider_keys_env"]


def test_missing_budget_and_fallback():
    assert "team_budgets" in ids(checks.check_config(CONFIGS["pine-analytics"]))
    assert {"fallbacks", "retries_timeout"} <= ids(checks.check_config(CONFIGS["lantern-edu"]))


def test_bad_yaml_reported():
    assert checks.check_config("a: [")["error"].startswith("config is not valid YAML")
    assert checks.check_config("- 1")["error"]


def test_rules_classify():
    assert health.classify_rules("Requests return 429 daily") == "rate_limit"
    assert health.classify_rules("All calls just stopped working") == "other"


def test_tiers_match_ground_truth():
    e = evaluate.run()
    assert e["tiers_correct"] == e["tiers_total"] == 6


def test_paraphrased_tickets_are_the_rules_misses():
    assert evaluate.run()["missed"] == ["T-202", "T-302"]


def test_summit_root_cause_links_to_config():
    r = account.review("summit-health", use_model=False)
    rc = {c["theme"]: c["finding"] for c in r["root_causes"]}
    assert rc["rate_limit"] in {"shared_limits", "team_limits"} and r["tier"] == "at_risk"
    assert r["checklist"][0]["id"] == "provider_keys_env"


def test_override_config_changes_result():
    fixed = CONFIGS["summit-health"].replace("sk-proj-live-0000", "os.environ/OPENAI_API_KEY")
    assert account.review("summit-health", fixed, False)["config"]["blockers"] == []


def test_quote_check_and_grounding():
    assert llm.quote_in("rejected after lunch", "We keep getting rejected after lunch even") and not llm.quote_in("banana", "We keep")
    assert llm.grounded("score 70", '{"score": 70}') and not llm.grounded("score 71", '{"score": 70}')


def test_model_classification_requires_quote(monkeypatch):
    def fake(system, prompt, visitor, n):
        return ('{"category": "budget", "quote": "stopped working"}', "fallback", "x")
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm, "_gateway", fake)
    r = account.review("ridge-logistics", use_model=True)
    t = next(t for t in r["tickets"] if t["id"] == "T-302")
    assert t["category"] == "budget" and t["source"] == "model"
    monkeypatch.setattr(llm, "_gateway", lambda *a: ('{"category": "budget", "quote": "invented words"}', "fallback", "x"))
    t = next(t for t in account.review("ridge-logistics")["tickets"] if t["id"] == "T-302")
    assert t["category"] == "other"


def test_roadmap_counts_recurring_gaps():
    g = {x["id"]: x for x in account.roadmap()["recurring"]}
    assert g["shared_limits"]["count"] == 1 and len(account.roadmap()["feature_asks"]) == 4


def test_exhausted_budget_leads_checklist():
    c = account.review("ridge-logistics", use_model=False)["checklist"]
    assert c[0]["id"] == "budget_exhausted" and c[0]["step"] == 1


def test_model_cannot_pick_theme_telemetry_does_not_support(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm, "_gateway", lambda *a: ('{"category": "provider_outage", "quote": "stopped working"}', "fallback", "x"))
    t = next(t for t in account.review("ridge-logistics")["tickets"] if t["id"] == "T-302")
    assert t["category"] == "other"
    assert "provider_outage" not in account.review("ridge-logistics", use_model=False)["model_options"]


def test_budget_ticket_points_at_exhausted_budget():
    rc = {c["theme"]: c["finding"] for c in account.review("ridge-logistics", use_model=False)["root_causes"]}
    assert rc["budget"] == "budget_exhausted"
