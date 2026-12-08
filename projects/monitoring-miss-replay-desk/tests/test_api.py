from fastapi.testclient import TestClient

from monitoring_miss.api import app

c = TestClient(app)


def test_health_and_index():
    assert c.get("/health").json()["ok"] is True
    assert "Monitoring" in c.get("/").text


def test_analyze_flow():
    r = c.post("/api/analyze", json={"scenario": "conn-exhaustion"}).json()
    assert r["earliest_gap"] == "aurora_connections" and r["replay"]["detected_by"] == "customer ticket"
    assert "minute 100" in r["facts"]


def test_propose_offline_is_labelled():
    r = c.post("/api/propose", json={"scenario": "restart-loop"}).json()
    assert r["used"] == "code" and "offline" in r["source"] and "aws_cloudwatch_metric_alarm" in r["terraform"]


def test_grade_endpoint():
    ok = c.post("/api/grade", json={"metric": "aurora_connections", "threshold": 200, "for_min": 3}).json()
    assert ok["accepted"] and ok["terraform"]
    bad = c.post("/api/grade", json={"metric": "aurora_connections", "threshold": 100, "for_min": 1}).json()
    assert not bad["accepted"] and not bad["terraform"]


def test_unknown_and_validation():
    assert c.post("/api/analyze", json={"scenario": "zzz"}).status_code == 404
    assert c.post("/api/grade", json={"metric": "x", "threshold": -1, "for_min": 1}).status_code == 422


def test_postmortem_and_eval():
    assert "minute" in c.post("/api/postmortem", json={}).json()["text"]
    assert c.get("/api/eval").json()["passed"]
