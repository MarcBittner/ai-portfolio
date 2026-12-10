import json

from gw import make_gateway


def test_health(client):
    assert client.get("/health").json()["status"] == "ok"


def test_pipelines_listed(client):
    p = client.get("/api/pipelines").json()
    assert [x["name"] for x in p] == ["GAMEPLAY_EVENTS", "AD_REVENUE_EVENTS", "STORE_RECEIPTS"]
    assert len(p[0]["hourly"]) == 24 and p[0]["current"]["per_million"] > 0


def test_tune_approve_audit(client):
    r = client.post("/api/tune", json={"pipeline": "GAMEPLAY_EVENTS"}).json()
    assert r["chosen"] == "search" and len(r["rollout"]) == 4
    assert "shard_count" in r["rollout"][0]["code"]
    assert client.post("/api/decide", json={"run": r["id"], "approve": True}).status_code == 200
    assert client.post("/api/decide", json={"run": r["id"], "approve": False}).status_code == 409
    assert any(a["pipeline"] == "GAMEPLAY_EVENTS" for a in client.get("/api/audit").json())


def test_abstain_has_nothing_to_approve(client):
    r = client.post("/api/tune", json={"pipeline": "STORE_RECEIPTS"}).json()
    assert r["abstain"] and r["chosen"] is None
    assert client.post("/api/decide", json={"run": r["id"], "approve": True}).status_code == 404


def test_unknown_pipeline(client):
    assert client.post("/api/tune", json={"pipeline": "NOPE"}).status_code == 404


def test_model_unavailable_is_labelled(client):
    r = client.post("/api/tune", json={"pipeline": "AD_REVENUE_EVENTS", "use_model": True}).json()
    assert "No usable model answer" in r["model"]["label"] and r["chosen"] == "search"


def test_model_good_proposal_replayed_and_chosen(client, monkeypatch):
    srv = make_gateway(json.dumps({"shards": 16, "flush_s": 60, "interval_min": 5,
                                   "size": "XSMALL", "debug_keep": 1}))
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{srv.server_port}")
    r = client.post("/api/tune", json={"pipeline": "AD_REVENUE_EVENTS", "use_model": True}).json()
    assert r["chosen"] == "model" and "small CPU model" in r["model"]["tier"]
    assert "shard_count = 16" in r["rollout"][0]["code"]


def test_model_dropping_proposal_rejected(client, monkeypatch):
    srv = make_gateway(json.dumps({"shards": 12, "flush_s": 300, "interval_min": 5,
                                   "size": "SMALL", "debug_keep": 0.25}))
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{srv.server_port}")
    r = client.post("/api/tune", json={"pipeline": "GAMEPLAY_EVENTS", "use_model": True}).json()
    assert r["chosen"] == "search" and "drops" in r["model"]["label"]


def test_model_garbage_reply(client, monkeypatch):
    srv = make_gateway("sorry, I cannot")
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{srv.server_port}")
    r = client.post("/api/tune", json={"pipeline": "GAMEPLAY_EVENTS", "use_model": True}).json()
    assert r["chosen"] == "search" and r["model"]["result"] is None


def test_note_template_without_gateway(client):
    r = client.post("/api/tune", json={"pipeline": "GAMEPLAY_EVENTS"}).json()
    n = client.post("/api/note", json={"run": r["id"]}).json()
    assert n["source"] == "template" and "a year" in n["text"]


def test_note_with_invented_number_rejected(client, monkeypatch):
    srv = make_gateway("This change saves 97% and $2,000,000 a year.")
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{srv.server_port}")
    r = client.post("/api/tune", json={"pipeline": "GAMEPLAY_EVENTS"}).json()
    n = client.post("/api/note", json={"run": r["id"]}).json()
    assert n["source"] == "template" and "97" in n["label"]


def test_note_with_checked_numbers_kept(client, monkeypatch):
    r = client.post("/api/tune", json={"pipeline": "GAMEPLAY_EVENTS"}).json()
    pct = r["pick"]["saving_pct"]
    srv = make_gateway(f"Gameplay telemetry gets {pct}% cheaper with freshness inside the SLO.")
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{srv.server_port}")
    n = client.post("/api/note", json={"run": r["id"]}).json()
    assert n["source"] == "model"


def test_bad_proposals_endpoint(client):
    for b in client.get("/api/bad-proposals").json():
        assert client.post("/api/bad-proposals", json={"id": b["id"]}).json()["accepted"] is False


def test_eval_endpoint(client):
    e = client.get("/api/eval").json()
    assert e["gate"] and e["total"] == 7
