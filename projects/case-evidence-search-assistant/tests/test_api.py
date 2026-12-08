import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("CASEFILE_DB", str(tmp_path / "t.db"))
    import importlib

    from casefile import api
    importlib.reload(api)
    return TestClient(api.app)


def test_health_and_index(client):
    assert client.get("/health").json()["status"] == "ok"
    assert "Case evidence search assistant" in client.get("/").text


def test_ask_abstain_queues_and_audits(client):
    r = client.post("/ask", json={"question": "What was the suspect's blood alcohol level?"}).json()
    assert r["status"] == "abstained" and r["queue_id"]
    q = client.get("/review").json()
    assert q[0]["status"] == "open"
    again = client.post("/ask", json={"question": "What was the suspect's blood alcohol level?"}).json()
    assert again["queue_id"] == r["queue_id"]


def test_resolve_needs_real_citation_and_persists(client):
    qid = client.post("/ask", json={"question": "Where was the suspect's phone at 23:00?"}).json()["queue_id"]
    page = client.get("/docs-list/REC-1/1").json()["text"]
    s = page.index("No tower data")
    bad = client.post(f"/review/{qid}/resolve", json={"doc": "REC-1", "page": 1, "start": s,
                                                       "end": 99999, "answer": "x"})
    assert bad.status_code == 422
    ok = client.post(f"/review/{qid}/resolve", json={"doc": "REC-1", "page": 1, "start": s,
                                                      "end": len(page), "answer": "No data after 22:10"})
    assert ok.status_code == 200, ok.text
    assert ok.json()["status"] == "resolved"
    assert client.post(f"/review/{qid}/resolve", json={"doc": "REC-1", "page": 1, "start": s,
                                                        "end": len(page), "answer": "again"}).status_code == 409
    log = client.get("/audit").json()
    assert any(e["action"] == "queue.resolved" and e["detail"]["queue_id"] == qid
               for e in log["entries"])
    assert log["chain"]["ok"]


def test_claim_correction_is_logged(client):
    r = client.post("/ask", json={"question": "What size is the van tire?"}).json()
    c = r["claims"][0]
    out = client.post("/claims/review", json={
        "question": r["question"], "doc": c["doc"], "page": c["page"], "start": c["start"],
        "end": c["end"], "action": "correct", "corrected_text": "225/75R16 commercial van tire"})
    assert out.status_code == 200
    log = client.get("/audit").json()["entries"]
    assert log[0]["action"] == "claim.corrected" and log[0]["detail"]["corrected_text"]


def test_audit_chain_detects_tampering(client):
    from casefile import api
    client.post("/ask", json={"question": "What size is the van tire?"})
    import sqlite3
    db = sqlite3.connect(api.store.path)
    db.execute("UPDATE audit SET actor='mallory' WHERE id=2")
    db.commit()
    assert client.get("/audit").json()["chain"]["ok"] is False


def test_pages_serve_redacted_text_only(client):
    for doc in client.get("/docs-list").json():
        for p in range(1, doc["pages"] + 1):
            t = client.get(f"/docs-list/{doc['id']}/{p}").json()["text"]
            assert "555-01" not in t and "512-44" not in t and "@" not in t


def test_eval_endpoint(client):
    e = client.get("/eval").json()
    assert e["gate"]["passed"] and e["false_positive_rate"] == 0


def test_bad_provider_rejected(client):
    assert client.post("/ask", json={"question": "hello there", "provider": "x"}).status_code == 422
