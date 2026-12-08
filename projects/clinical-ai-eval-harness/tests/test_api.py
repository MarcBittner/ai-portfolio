import pytest
from fastapi.testclient import TestClient

from clinical_eval.api import create_app


@pytest.fixture()
def client():
    return TestClient(create_app(":memory:"))


def test_health_and_page(client):
    assert client.get("/health").json()["status"] == "ok"
    assert "Clinical AI eval harness" in client.get("/").text


def test_preloaded_baseline_run(client):
    runs = client.get("/api/runs").json()
    assert len(runs["runs"]) == 1 and runs["chain"]["ok"]
    ds = client.get("/api/dataset").json()
    assert ds["n"] == 80 and ds["leak_audit"]["leaking"] == 60


def test_run_is_reproduced_from_registry(client):
    body = client.post("/api/run", json={"candidate": "v3-audio-light"}).json()
    assert body["gate"]["passed"] is False and "audio" in body["gate"]["failing_slices"]
    v = client.get(f"/api/runs/{body['run_id']}/verify").json()
    assert v["reproduced"] and v["hash_matches"] and v["dataset_hash"]
    assert client.get("/api/runs").json()["chain"]["ok"]


def test_uncalibrated_grader_refused(client):
    r = client.post("/api/run", json={"judge": "naive-judge"})
    assert r.status_code == 409
    assert r.json()["detail"]["error"] == "grader_not_calibrated"
    assert len(client.get("/api/runs").json()["runs"]) == 1


def test_bad_input_rejected(client):
    assert client.post("/api/run", json={"candidate": "nope"}).status_code == 400
    assert client.get("/api/runs/999").status_code == 404
    assert client.get("/api/cases/zzz").status_code == 404


def test_cluster_becomes_persistent_test_case(client):
    run = client.post("/api/run", json={"candidate": "v3-audio-light"}).json()
    r = client.post("/api/clusters/add", json={"run_id": run["run_id"], "mode": "ignored_modality"}).json()
    assert len(r["added"]) == 20 and r["cases_now"] == 100
    again = client.post(
        "/api/clusters/add", json={"run_id": run["run_id"], "mode": "ignored_modality"}
    ).json()
    assert again["added"] == []
    nxt = client.post("/api/run", json={"candidate": "v2-negation-aware"}).json()
    assert nxt["slices"]["regression"]["n"] == 20
    assert client.get(f"/api/runs/{nxt['run_id']}/verify").json()["reproduced"]
    case = client.get("/api/cases/" + r["added"][0]["id"]).json()
    assert case["slice"] == "regression" and "answer key" not in case["note"].lower()


def test_unknown_cluster_404(client):
    run = client.post("/api/run", json={}).json()
    assert client.post("/api/clusters/add", json={"run_id": run["run_id"], "mode": "zzz"}).status_code == 404


def test_live_judge_labels_tier_without_gateway(client, monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    r = client.post("/api/judge/live", json={"case_id": "c001"}).json()
    assert r["model"]["tier"] == "offline" and r["rubric"]["supported"] is True


def test_audit_endpoint(client):
    a = client.get("/api/audit?judge=naive-judge").json()
    assert a["calibrated"] is False and a["disagreements"]
