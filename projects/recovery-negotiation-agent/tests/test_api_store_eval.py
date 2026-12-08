from recoveryagent.evaluate import main, run
from recoveryagent.experiment import run as experiment


def test_health_and_pages(client):
    assert client.get("/health").json()["status"] == "ok"
    assert "Recovery negotiation agent" in client.get("/").text
    d = client.get("/api/accounts").json()
    assert len(d["accounts"]) == 6 and len(d["guided"]) == 7


def test_account_detail_and_404(client):
    d = client.get("/api/accounts/A-1001").json()
    assert d["contact"]["action"] == "contact" and d["settlements"][0]["months"] == 24
    assert client.get("/api/accounts/nope").status_code == 404


def test_turn_review_approve_audit_roundtrip(client):
    body = {"session": "sess-api-1", "account_id": "A-1002", "message": "I lost my job"}
    r = client.post("/api/turn", json=body).json()
    rid = r["review"]["id"]
    assert client.post(f"/api/review/{rid}/approve", json={"note": ""}).status_code == 422
    assert client.post(f"/api/review/{rid}/approve", json={"note": "verified hardship letter"}).json()["status"] == "approved"
    assert client.post(f"/api/review/{rid}/approve", json={"note": "again"}).status_code == 404
    a = client.get("/api/audit", params={"session": "sess-api-1"}).json()
    assert a["chain"]["ok"] and [e["kind"] for e in a["entries"]] == ["turn", "review_approved"]


def test_audit_chain_detects_tampering(client, store):
    client.post("/api/turn", json={"session": "sess-api-2", "account_id": "A-1001", "message": "hello there"})
    client.post("/api/turn", json={"session": "sess-api-2", "account_id": "A-1001", "message": "options"})
    assert store.verify_chain()["ok"]
    store.audit[0]["detail"]["intent"] = "accept"
    assert store.verify_chain() == {"ok": False, "broken_at": 1}


def test_turn_validation(client):
    assert client.post("/api/turn", json={"session": "x", "account_id": "A-1001", "message": "hi"}).status_code == 422
    assert client.post("/api/turn", json={"session": "sess-3", "account_id": "ZZ", "message": "hi"}).status_code == 404


def test_eval_gate_passes():
    r = run()
    assert r["guard"]["caught"] == r["guard"]["bad_probes"] and r["guard"]["false_blocks"] == 0
    assert main.__module__


def test_experiment_deterministic_and_ordered():
    a, b = experiment(), experiment()
    assert a == b
    res = a["results"]
    assert res["fixed_email_midday"]["rate"] < res["history_greedy"]["rate"] < res["thompson"]["rate"] <= res["oracle_best_possible"]["rate"]


def test_prewarm_requests_cover_guided_path_within_small_lane():
    from recoveryagent.prewarm import requests

    reqs = requests()
    assert len(reqs) > 20 and all(r["max_tokens"] <= 60 and r["model"] is None for r in reqs)
    assert any("$76.67" in r["messages"][1]["content"] for r in reqs)
