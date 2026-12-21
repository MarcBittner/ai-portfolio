from fastapi.testclient import TestClient

from rdplan import api

c = TestClient(api.app)


def test_health_and_ui():
    assert c.get("/health").json()["ok"] is True
    assert "Research index cost planner" in c.get("/").text


def test_search_returns_plan_with_cost():
    j = c.post("/api/search", json={"q": "lithium dendrite", "kind": "patent", "year_from": 2025}).json()
    assert j["strategy"] == "hybrid" and j["units"] > 0 and j["results"]


def test_rejects_bad_input_with_422_not_500():
    assert c.post("/api/search", json={"q": "x", "strategy": "magic"}).status_code == 422
    assert c.post("/api/search", json={"q": "x", "limit": 5000}).status_code == 422


def test_unhandled_error_is_structured_and_counted(monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("disk gone")

    monkeypatch.setattr(api.planner, "plan_and_run", boom)
    r = c.post("/api/search", json={"q": "x"})
    assert r.status_code == 500 and r.json()["error"] == "internal_error" and r.json()["request_id"] == r.headers["x-request-id"]
    assert api.metrics.snapshot()["routes"]["/api/search"]["errors"] >= 1


def test_ingest_sample_batch_quarantines_three_and_lists_them():
    before = c.get("/api/stats").json()["quarantined"]
    j = c.post("/api/ingest", json=c.get("/api/sample-batch").json()).json()
    assert j["quarantined"] == 3 and j["accepted"] + j["updated"] == 3
    assert c.get("/api/stats").json()["quarantined"] == before + 3
    assert len(c.get("/api/quarantine").json()["rows"]) >= 3


def test_outage_flow_raises_alert_then_recovers():
    c.post("/api/faults", json={"search_index": "down"})
    j = c.post("/api/search", json={"q": "lithium"}).json()
    assert j["degraded"]
    assert any(a["name"] == "search index down" for a in c.get("/api/metrics").json()["alerts"])
    c.post("/api/faults", json={"search_index": "up"})
    assert c.post("/api/search", json={"q": "lithium"}).json()["degraded"] is None
