import json

from gw import make_gateway
from qtune.cases import BY_ID


def test_health(client):
    assert client.get("/health").json()["status"] == "ok"


def test_tune_approve_audit(client):
    r = client.post("/api/tune", json={"case": "unread-inbox"}).json()
    assert r["chosen"] == "deterministic"
    assert r["deterministic"]["result"]["migration"]
    assert client.post("/api/decide", json={"run": r["id"], "approve": True}).status_code == 200
    assert client.post("/api/decide", json={"run": r["id"], "approve": False}).status_code == 409
    assert any(a["case"] == "unread-inbox" for a in client.get("/api/audit").json())


def test_abstain_on_primary_key_lookup(client):
    r = client.post("/api/tune", json={"case": "member-profile"}).json()
    assert r["abstain"] and r["chosen"] is None
    assert client.post("/api/decide", json={"run": r["id"], "approve": True}).status_code == 404


def test_unknown_case(client):
    assert client.post("/api/tune", json={"case": "nope"}).status_code == 404


def test_model_unavailable_is_labelled(client):
    r = client.post("/api/tune", json={"case": "unread-inbox", "use_model": True}).json()
    assert "No usable model answer" in r["model"]["label"] and r["chosen"] == "deterministic"


def test_model_good_proposal_is_verified_and_chosen(client, monkeypatch):
    reply = json.dumps({"index": {"columns": ["coach_id", "sent_at"],
                                  "where": "read_at IS NULL", "desc": "sent_at"}})
    srv = make_gateway(reply)
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{srv.server_port}")
    r = client.post("/api/tune", json={"case": "unread-inbox", "use_model": True}).json()
    assert r["chosen"] == "model" and "small CPU model" in r["model"]["tier"]


def test_model_bad_proposal_rejected_then_fallback(client, monkeypatch):
    srv = make_gateway(json.dumps({"index": {"columns": ["nope"]}}))
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{srv.server_port}")
    r = client.post("/api/tune", json={"case": "unread-inbox", "use_model": True}).json()
    assert r["chosen"] == "deterministic" and "rejected" in r["model"]["label"]


def test_model_garbage_reply(client, monkeypatch):
    srv = make_gateway("sorry, I cannot")
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{srv.server_port}")
    r = client.post("/api/tune", json={"case": "day-total", "use_model": True}).json()
    assert r["chosen"] == "deterministic" and r["model"]["result"] is None


def test_bad_proposals_endpoint(client):
    for b in client.get("/api/bad-proposals").json():
        assert client.post("/api/bad-proposals", json={"id": b["id"]}).json()["accepted"] is False


def test_eval_gate(client):
    e = client.get("/api/eval").json()
    assert e["gate"] and e["total"] == len(BY_ID) + 3
