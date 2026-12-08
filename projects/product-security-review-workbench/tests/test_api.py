from fastapi.testclient import TestClient

from psrw import api, evaluation

c = TestClient(api.app)


def test_health_and_state():
    assert c.get("/health").json()["status"] == "ok"
    s = c.get("/api/state").json()
    assert len(s["samples"]) == 12 and len(s["reports"]) == 17
    assert all("gold" not in r for r in s["reports"])


def test_review_endpoint_and_validation():
    s = c.get("/api/state").json()["samples"][0]
    r = c.post("/api/review", json={"text": s["text"]}).json()
    assert r["tier"].startswith("Tier 1") and "job" not in r
    assert c.post("/api/review", json={"text": "short"}).status_code == 422


def test_triage_endpoint():
    t = c.post("/api/triage", json={}).json()
    assert t["results"][0]["points"] >= t["results"][-1]["points"]
    assert t["systemic"] and t["note"]


def test_model_job_without_gateway_reports_not_used():
    s = c.get("/api/state").json()["samples"][0]
    r = c.post("/api/review", json={"text": s["text"], "use_model": True}).json()
    import time
    for _ in range(50):
        j = c.get("/api/job/" + r["job"]).json()
        if j["state"] == "done":
            break
        time.sleep(0.05)
    assert j["used"] is False and "Model not used" in j["note"]
    assert c.get("/api/job/nope").status_code == 404


def test_eval_gate_passes_and_is_reproducible():
    e = c.get("/api/eval").json()
    assert e["gate"]["pass"] and e == c.get("/api/eval").json()
    assert e["reports"]["severity_accuracy"] > e["reports"]["reporter_claimed_severity_accuracy"]
    assert evaluation.evaluate()["metrics"] == e["metrics"]


def test_index_served():
    assert "Product security review workbench" in c.get("/").text
