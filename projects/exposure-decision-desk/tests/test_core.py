import pytest
from fastapi.testclient import TestClient

from exposuredesk import api, engine, gateway, team

client = TestClient(api.app)
DB, STATS = engine.build()
ITEMS = {f["id"]: f for f in engine.exposures(DB)}


@pytest.fixture(autouse=True)
def _clean():
    api.PROPOSALS.clear()


def test_ingest_ignores_redelivery_and_order():
    assert STATS["duplicates"] == 3
    assert engine.ingest(DB, list(reversed(engine.events())))["applied"] == 0


def test_attack_path_follows_edges_to_a_critical_asset():
    assert ITEMS["F01"]["path"] == ["A01", "A05", "A07"]
    assert ITEMS["F03"]["path"] == []


def test_proof_beats_severity():
    assert ITEMS["F04"]["verdict"] == "fix_now" and ITEMS["F04"]["cvss"] < 7
    assert ITEMS["F02"]["verdict"] == "accept" and ITEMS["F02"]["cvss"] > 9


def test_eval_gate_passes_and_beats_severity_baseline():
    e = engine.evaluate(list(ITEMS.values()))
    assert e["gate"] == "pass", e
    assert sum(r["desk"] for r in e["rows"]) > sum(r["severity_only"] for r in e["rows"])


def test_draft_checks():
    f = ITEMS["F01"]
    assert engine.check_draft(engine.template_memo(f), f) is None
    assert "figure" in engine.check_draft("This costs 500 dollars a day.", f)
    assert "cites" in engine.check_draft("Same as CVE-2020-1234.", f)
    assert "contradicts" in engine.check_draft("This one can wait.", f)
    assert "claims" in engine.check_draft("The finding is mitigated.", f)
    assert "score" not in engine.prompt_facts(f)
    assert "risky" in engine.check_draft("Waiting is risky.", ITEMS["F09"])


def test_model_draft_is_checked(monkeypatch):
    reply = {"tier": "free", "label": "x", "model": "m", "ms": 1}
    monkeypatch.setattr(gateway, "chat", lambda *a, **k: reply | {"text": "There are 0 risks here."})
    r = client.post("/api/memo/F01", json={}).json()
    assert r["drafted_by"] == "template" and r["rejected_draft"]
    monkeypatch.setattr(gateway, "chat", lambda *a, **k: reply | {"text": "IT should fix this now."})
    assert client.post("/api/memo/F01", json={}).json()["drafted_by"] == "model (free tier)"
    monkeypatch.setattr(gateway, "chat", lambda *a, **k: reply | {"tier": "offline", "text": "x"})
    assert client.post("/api/memo/F01", json={}).json()["drafted_by"] == "template"


def test_scripted_bad_draft_is_rejected():
    r = client.post("/api/memo/F01", json={"sample_bad_draft": True}).json()
    assert r["rejected_draft"] and r["drafted_by"] == "template"


def test_risk_acceptance_gate():
    body = {"finding": "F01", "reason": "we would rather not", "proposer": "Analyst"}
    assert client.post("/api/proposals", json=body).status_code == 409
    pid = client.post("/api/proposals", json=body | {"finding": "F02"}).json()["id"]
    assert client.post(f"/api/proposals/{pid}", json={"approve": True, "approver": " analyst "}).status_code == 403
    assert client.post(f"/api/proposals/{pid}", json={"approve": True, "approver": "Lead"}).status_code == 200
    assert client.post(f"/api/proposals/{pid}", json={"approve": True, "approver": "Lead"}).status_code == 409


def test_team_scorecard_and_mvp():
    assert team.scorecard()[0]["misses"] and not team.scorecard()[2]["misses"]
    assert team.oncall()["overloaded"] == ["Engineer A"]
    cut = [m for m in team.mvp(10) if m["order"]]
    assert sum(m["weeks"] for m in cut) <= 10 and cut[0]["item"].startswith("Ingest")
    assert client.get("/api/team?weeks=0").status_code == 422


def test_pages():
    assert client.get("/health").json()["status"] == "ok"
    assert "Exposure decision desk" in client.get("/").text
    assert client.get("/api/exposures").json()["eval"]["gate"] == "pass"
