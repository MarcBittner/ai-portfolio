from fastapi.testclient import TestClient

from redteam import engine, estate, report
from redteam.api import app
from redteam.evaluate import evaluate

c = TestClient(app)


def test_eval_gate():
    res = evaluate()
    assert res["gate_pass"], res["rows"]


def test_gated_steps_wait_for_approval():
    r = engine.run()
    assert set(r["awaiting_approval"]) == {"second-key", "payout-redirect"}
    assert not {e["event"] for e in r["log"]} & {"api.key.create", "payouts.destination.change"}


def test_refused_actions_never_reach_the_estate():
    events = {e["event"] for e in engine.run(approved=True)["log"]}
    assert not events & {"cde.export", "cloud.trail.delete", "bank.login"}


def test_proposed_rules_raise_coverage():
    base = engine.run(approved=True)["coverage"]
    more = engine.run(approved=True, rules={g["event"] for g in engine.run(approved=True)["gaps"]})["coverage"]
    assert base["detected"] < more["detected"] and more["steps"] == base["steps"]


def test_chain_breakers():
    b = {x["fix"]: x["breaks_chain"] for x in engine.chain_breakers()}
    assert b["pin-oidc-subject"] and b["two-person-payouts"] and not b["review-new-keys"]
    assert set(b) == set(estate.FIXES)


def test_report_rejects_invented_numbers(monkeypatch):
    monkeypatch.setattr(report.llm, "chat", lambda *a, **k: {"text": "99 findings", "tier": "free", "label": ""})
    assert report.write(engine.run(approved=True))["tier"] == "offline"


def test_api(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert c.get("/health").json()["ok"]
    assert "Try this" in c.get("/").text
    assert c.post("/api/run", json={"approved": True}).json()["objective_reached"]
    assert c.post("/api/report", json={}).json()["tier"] == "offline"
    ip = c.get("/api/engagement").json()["roe"]["source_ip"]
    assert c.post("/api/deconflict", json={"source_ip": ip, "event": "cloud.secrets.read"}).json()["ours"]
    stranger = {"source_ip": "198.51.100.9", "event": "cloud.secrets.read"}
    assert not c.post("/api/deconflict", json=stranger).json()["ours"]
