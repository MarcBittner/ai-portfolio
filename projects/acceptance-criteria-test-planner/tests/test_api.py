from actp import evaluate
from actp.samples import SAMPLES


def test_health_and_samples(client):
    h = client.get("/health").json()
    assert h["status"] == "ok" and h["samples"] == 3
    assert len(client.get("/api/samples").json()) == 3


def test_plan_is_instant_and_offline_safe(client):
    r = client.post("/api/plan", json={"text": SAMPLES[0]["text"]}).json()
    assert r["rank_order"] == ["S1", "S4", "S2", "S3", "S5", "S6"]
    assert r["covered"] == ["S1", "S4", "S2", "S5"]
    assert "summary_template" in r and r["facts"]["covered"] == 4


def test_plan_budget_override_and_errors(client):
    r = client.post("/api/plan", json={"text": SAMPLES[0]["text"], "budget_hours": 4}).json()
    assert r["covered"] == ["S1", "S5"]
    assert client.post("/api/plan", json={"text": "just prose, no story blocks here"}).status_code == 422
    assert client.post("/api/plan", json={"text": SAMPLES[0]["text"], "budget_hours": 999}).status_code == 422


def test_clarify_without_gateway_labels_offline(client):
    r = client.post("/api/clarify", json={"text": SAMPLES[0]["text"]}).json()
    assert r["extra_questions"] == [] and r["model"]["ran"] is False
    assert r["summary"]["tier"] == "offline" and "no gateway" in r["summary"]["label"]
    assert "covers 4 of 6 stories" in r["summary"]["text"]
    assert r["plan"]["rank_order"][0] == "S1"


def test_eval_gate_passes(client):
    r = client.get("/api/eval").json()
    assert r["gate_pass"] is True
    assert r["field_checks"]["ok"] == r["field_checks"]["total"]
    assert evaluate.run()["gate_pass"] is True


def test_index_serves_ui(client):
    r = client.get("/")
    assert r.status_code == 200 and "Acceptance criteria test planner" in r.text
