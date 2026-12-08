import time

from feedlab.api import hub


def test_health_and_info(client):
    assert client.get("/health").json()["status"] == "ok"
    info = client.get("/api/info").json()
    assert "ACME" in info["symbols"] and info["samples"]


def test_ask_endpoint_answers_offline(client):
    r = client.post("/api/ask", json={"question": "Show me the VWAP for CRUX", "use_model": False})
    assert r.status_code == 200 and r.json()["status"] == "answered"
    assert client.post("/api/ask", json={"question": ""}).status_code == 400


def test_quality_and_explain_fall_back_to_template(client):
    f = client.get("/api/quality").json()["findings"]
    assert {x["kind"] for x in f} >= {"crossed_quote", "silent_symbol"}
    r = client.post("/api/explain", json={"id": f[0]["id"]}).json()
    assert r["source"] == "template" and f[0]["sym"] in r["text"]
    assert client.post("/api/explain", json={"id": "nope"}).status_code == 404


def test_eval_endpoint(client):
    assert client.get("/api/eval").json()["passed"] is True


def test_websocket_streams_stalls_reports_gap_and_replays(client):
    with client.websocket_connect("/ws?cap=8") as ws:
        assert ws.receive_json()["type"] == "hello"
        first = ws.receive_json()
        assert first["type"] == "tick" and "lat_us" in first
        ws.send_json({"type": "stall", "ms": 400})
        gap = None
        deadline = time.time() + 5
        while time.time() < deadline and gap is None:
            m = ws.receive_json()
            if m["type"] == "gap":
                gap = m
        assert gap and gap["from"] <= gap["to"]
        ws.send_json({"type": "replay", "from_seq": gap["from"], "to_seq": gap["to"]})
        seen = set()
        while time.time() < deadline:
            m = ws.receive_json()
            if m["type"] == "replay_info":
                assert m["count"] == gap["to"] - gap["from"] + 1
                break
        for _ in range(m["count"] + 40):
            t = ws.receive_json()
            if t.get("replay"):
                seen.add(t["seq"])
        assert set(range(gap["from"], gap["to"] + 1)) <= seen


def test_replay_endpoint_and_stats(client):
    time.sleep(0.2)
    r = client.get(f"/api/replay?from_seq={max(1, hub.seq - 5)}").json()
    assert r["ticks"] and not r["truncated"]
    assert "p99_us" in client.get("/api/stats").json()
