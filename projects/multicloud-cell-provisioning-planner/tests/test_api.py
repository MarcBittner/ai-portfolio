from cellplan.data import SCENARIOS


def test_health_and_page(client):
    assert client.get("/health").json()["status"] == "ok"
    assert "Multicloud cell provisioning planner" in client.get("/").text


def test_scenarios_and_review(client):
    assert {s["id"] for s in client.get("/api/scenarios").json()["scenarios"]} == set(SCENARIOS)
    r = client.post("/api/review", json={"scenario": "release-2026-12"}).json()
    assert len(r["findings"]) == 5 and r["proposed"]["ready"]
    assert client.post("/api/review", json={"scenario": "nope"}).status_code == 404


def test_bad_document_is_422(client):
    r = client.post("/api/review", json={"text": "cells: {}"})
    assert r.status_code == 422 and "cells" in r.json()["error"]


def test_oversized_body_is_413(client):
    assert client.post("/api/review", content=b"x" * 300_000, headers={"content-type": "application/json"}).status_code == 413


def test_apply_flow(client):
    rev = client.post("/api/review", json={"scenario": "ingress-all-at-once"}).json()
    h = rev["proposed"]["hash"]
    blocked = client.post("/api/apply", json={"scenario": "ingress-all-at-once", "target": "requested", "approver": "Ana", "plan_hash": h})
    assert blocked.status_code == 409 and len(blocked.json()["findings"]) == 4
    assert client.post("/api/apply", json={"scenario": "ingress-all-at-once", "approver": "", "plan_hash": h}).status_code == 422
    ok = client.post("/api/apply", json={"scenario": "ingress-all-at-once", "approver": "Ana", "plan_hash": h})
    assert ok.status_code == 200 and ok.json()["applied"]


def test_explain_offline_is_labelled(client):
    r = client.post("/api/explain", json={"scenario": "release-2026-12", "kind": "plan"}).json()
    assert r["tier"] == "offline" and "template" in r["label"] and "7" in r["text"]
    fid = "QUOTA_EXCEEDED:aws-usw2-a"
    assert "448 vCPU" in client.post("/api/explain", json={"scenario": "release-2026-12", "kind": "finding", "id": fid}).json()["text"]
    assert client.post("/api/explain", json={"scenario": "release-2026-12", "kind": "finding", "id": "x"}).status_code == 404


def test_eval_endpoint(client):
    assert client.get("/api/eval").json()["passed"]
