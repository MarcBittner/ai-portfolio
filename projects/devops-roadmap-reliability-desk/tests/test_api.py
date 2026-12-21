from fastapi.testclient import TestClient

from devops_desk.api import app
from devops_desk.bad import BAD_PLANS

client = TestClient(app)


def test_health_and_page():
    h = client.get("/health").json()
    assert h["status"] == "ok"
    assert h["scenarios"] == 5
    page = client.get("/")
    assert page.status_code == 200
    assert "DevOps roadmap and reliability desk" in page.text


def test_scenarios_initiatives_and_changes():
    scenarios = client.get("/api/scenarios").json()
    assert [s["id"] for s in scenarios][0] == "steady-quarter"
    assert all(s["capacity"]["strategic"] > 0 for s in scenarios)
    inits = client.get("/api/initiatives").json()
    ids = {i["id"] for i in inits}
    assert {"service-template", "gitops-delivery", "restore-drills", "audit-evidence"} <= ids
    assert {i["discipline"] for i in inits} == {"devops", "database", "security"}
    changes = client.get("/api/changes").json()
    assert any(c["id"] == "schema-migration" for c in changes)


def test_plan_includes_ops_and_dora_and_passes_check():
    p = client.post("/api/plan", json={"scenario": "steady-quarter"}).json()
    assert p["spent"] <= p["capacity"]["strategic"]
    assert len(p["order"]) >= 5
    assert p["ops"]["paging"]["today"] == 84
    assert p["ops"]["dr"]["today"]["ready"] is False
    assert len(p["dora"]["metrics"]) == 4
    r = client.post("/api/check", json={"scenario": "steady-quarter", "picks": p["order"]}).json()
    assert r["accepted"] is True
    assert r["reason"] == ""


def test_unknown_scenario_and_change_are_404():
    assert client.post("/api/plan", json={"scenario": "x"}).status_code == 404
    assert client.post("/api/delivery", json={"scenario": "steady-quarter", "change": "x"}).status_code == 404


def test_bad_plans_via_api_all_rejected():
    bad = client.get("/api/bad-plans").json()
    assert len(bad) == len(BAD_PLANS)
    for b in bad:
        r = client.post("/api/check", json={"scenario": b["scenario"], "picks": b["picks"]}).json()
        assert r["accepted"] is False and r["reason"], b["id"]


def test_delivery_api():
    d = client.post("/api/delivery", json={"scenario": "steady-quarter", "change": "schema-migration"}).json()
    assert d["verdict"] in ("partly manual", "fully automated")
    assert d["steps"]
    assert d["change"]["id"] == "schema-migration"


def test_brief_api_rule_written():
    r = client.post("/api/brief", json={"scenario": "steady-quarter", "use_llm": False}).json()
    assert r["used_model"] is False
    assert "DevOps" in r["text"] and "Database Engineering" in r["text"]
