import math

from fastapi.testclient import TestClient

from gwlab import llm, planner, scenario
from gwlab.api import app
from gwlab.catalog import MODELS, VENDORS
from gwlab.evaluate import run as run_eval
from gwlab.sim import Policy, Scenario, simulate

SURGE = Scenario(surge=10, agent_share=0.35, outage_vendor="aster")
client = TestClient(app)


def test_catalog_shape():
    assert len(VENDORS) == 6 and len(MODELS) == 50 and len({m.id for m in MODELS}) == 50


def test_normal_day_meets_slos_and_surge_breaks_them():
    assert simulate(Scenario(), Policy())["breaches"] == []
    surged = simulate(SURGE, Policy())
    assert surged["breaches"] and surged["shed_pct"] > 10


def test_tokens_are_conserved_and_cost_adds_up():
    r = simulate(SURGE, Policy())
    assert math.isclose(sum(r["vendor_share_pct"].values()), 100, abs_tol=0.5)
    assert abs(sum(r["cost_by_team"].values()) - r["cost_usd"]) <= 2


def test_fallback_keeps_traffic_answered_during_an_outage():
    sc = Scenario(outage_vendor="dune")  # the cheapest vendor, so pinned traffic goes there
    assert simulate(sc, Policy())["shed_pct"] == 0
    assert simulate(sc, Policy(fallback=False))["shed_pct"] > 0


def test_guard_blocks_unsafe_and_invalid_changes():
    result = planner.judge(SURGE, Policy(), {"fallback": False, "reserved_capacity": 50, "x": 1})
    assert result["verdict"] == "blocked"
    assert len(result["blocks"]) >= 3
    assert result["policy"]["reserved_capacity"] == 1.0


def test_rule_planner_clears_the_surge():
    result = planner.propose(SURGE, Policy(), use_model=False)
    assert result["verdict"] == "passed" and not result["after"]["breaches"]


def _fake(monkeypatch, text):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply(text, "fallback", "small", 1, 1))


def test_model_reply_is_judged_by_the_simulator(monkeypatch):
    _fake(monkeypatch, 'sure: {"changes": {"fallback": false}, "reason": "cheaper"}')
    result = planner.propose(SURGE, Policy(), use_model=True)
    assert result["source"] == "model" and result["verdict"] == "blocked"


def test_rejection_reasons_are_sent_back_to_the_model(monkeypatch):
    replies = ['{"changes": {"fallback": false}}',
               '{"changes": {"cache": "prefix", "reserved_capacity": 4}}']
    prompts = []

    def chat(system, prompt, **kwargs):
        prompts.append(prompt)
        return llm.Reply(replies[len(prompts) - 1], "fallback", "small", 1, 1)

    monkeypatch.setattr(llm, "chat", chat)
    result = planner.propose(SURGE, Policy(), use_model=True)
    assert result["verdict"] == "passed" and len(result["attempts"]) == 2
    assert "turns off vendor fallback" in prompts[1]


def test_unusable_reply_falls_back_with_a_note(monkeypatch):
    _fake(monkeypatch, "I cannot help")
    result = planner.propose(SURGE, Policy(), use_model=True)
    assert result["source"] == "rules" and "unusable" in result["note"]


def test_scenario_drops_a_vendor_the_text_never_named(monkeypatch):
    _fake(monkeypatch, '{"surge": 99, "outage_vendor": "elm"}')
    out = scenario.parse("big launch next week", use_model=True)
    assert out["scenario"].surge == 15 and out["scenario"].outage_vendor == ""


def test_only_passed_proposals_can_be_approved():
    body = {"scenario": {"surge": 10, "outage_vendor": "aster"}}
    bad = client.post("/api/check", json={**body, "changes": {"fallback": False}}).json()
    assert client.post(f"/api/approve/{bad['id']}").status_code == 409
    good = client.post("/api/propose", json={**body, "use_model": False}).json()
    approved = client.post(f"/api/approve/{good['id']}").json()
    assert "router_settings" in approved["config_yaml"]
    assert client.post("/api/approve/nope").status_code == 404


def test_pages_and_eval_gate():
    assert client.get("/health").json()["ok"]
    assert "surge lab" in client.get("/").text
    assert run_eval()["gate"] == "pass"
    bad = client.post("/api/simulate", json={"scenario": {"outage_vendor": "zz"}})
    assert bad.status_code == 422
