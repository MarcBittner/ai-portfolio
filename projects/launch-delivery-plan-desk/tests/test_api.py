from fastapi.testclient import TestClient

from launch_desk.api import app
from launch_desk.data import SAMPLES

client = TestClient(app)


def test_health_and_index():
    assert client.get("/health").json()["ok"] is True
    assert "launch-delivery-plan-desk" in client.get("/").text


def test_plan_endpoint_clean_and_broken():
    ok = client.post("/api/plan", json={"plan": SAMPLES["clean"]["plan"]}).json()
    assert ok["committable"] and ok["launch_week"] == 15
    bad = client.post("/api/plan", json={"plan": SAMPLES["broken"]["plan"]}).json()
    assert not bad["committable"] and bad["launch_week"] is None


def test_review_endpoint_refuses_uncommittable_plan():
    s = SAMPLES["broken"]
    r = client.post("/api/review", json={"plan": s["plan"], "updates": "", "week": 1}).json()
    assert r["committable"] is False and "confidence" not in r


def test_review_endpoint_returns_both_languages():
    s = SAMPLES["clean"]
    r = client.post("/api/review", json={"plan": s["plan"], "updates": s["updates"], "week": s["week"]}).json()
    assert r["committable"] and r["summary_es"] and r["summary_en"]
