import pytest
from fastapi.testclient import TestClient

from evalarch.api import create_app


@pytest.fixture()
def client():
    return TestClient(create_app(":memory:"))


def test_health_and_page(client):
    assert client.get("/health").json()["status"] == "ok"
    assert "LLM evaluation architecture" in client.get("/").text


def test_meta_lists_candidates(client):
    m = client.get("/api/meta").json()
    assert [c["name"] for c in m["candidates"]][0] == "prod-baseline"
    assert m["n"] == 80 and m["counts"]["rag"] == 20


def test_run_gate_and_block(client):
    ok = client.post("/api/run", json={"candidate": "v2-retrieval-tuned"}).json()
    assert ok["gate"]["passed"]
    bad = client.post("/api/run", json={"candidate": "v2-fast-path"}).json()
    assert bad["gate"]["failing_slices"] == ["summarization", "triage"]


def test_naive_judge_refused_and_not_recorded(client):
    r = client.post("/api/run", json={"candidate": "prod-baseline", "judge": "naive"})
    assert r.status_code == 409 and "agrees with clinicians" in r.json()["detail"]["message"]
    assert client.get("/api/runs").json()["runs"] == []


def test_registry_verify_reproduces(client):
    rid = client.post("/api/run", json={"candidate": "v2-fast-path"}).json()["run_id"]
    assert client.get(f"/api/runs/{rid}/verify").json()["reproduced"] is True
    assert client.get("/api/runs/999/verify").status_code == 404


def test_cluster_to_regression_case_persists(client):
    run = client.post("/api/run", json={"candidate": "v2-fast-path"}).json()
    key = "triage:under_triage_emergent"
    added = client.post("/api/clusters/add", json={"run_id": run["run_id"], "key": key}).json()["added"]
    assert len(added) == 4
    assert client.post("/api/clusters/add", json={"run_id": run["run_id"], "key": key}).json()["added"] == []
    assert client.get("/api/meta").json()["counts"]["regression"] == 4
    again = client.post("/api/run", json={"candidate": "v2-fast-path"}).json()
    assert again["slices"]["regression"]["rate"] == 0
    rid = again["run_id"]
    assert client.get(f"/api/runs/{rid}/verify").json()["reproduced"] is True


def test_run_all_scale_out(client):
    r = client.post("/api/run-all", json={}).json()
    assert [c["candidate"] for c in r["candidates"]] == ["prod-baseline", "v2-retrieval-tuned", "v2-fast-path"]
    assert [c["gate"]["passed"] for c in r["candidates"]] == [True, True, False]


def test_live_judge_without_gateway_is_labelled_offline(client, monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    r = client.post("/api/judge/live").json()
    assert r["n"] == 4 and all(x["tier"] == "offline" and x["model"] is None for x in r["rows"])
    assert r["rubric_agrees"] >= 3


def test_unknown_candidate(client):
    assert client.post("/api/run", json={"candidate": "nope"}).status_code == 404
