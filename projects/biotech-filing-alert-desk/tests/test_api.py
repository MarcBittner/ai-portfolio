import json

from bioalert import enrich, llm, store


def rpc(client, method, params=None, mid=1):
    return client.post("/mcp", json={"jsonrpc": "2.0", "id": mid, "method": method, "params": params or {}})


def test_health_and_page(client):
    assert client.get("/health").json()["status"] == "ok"
    assert "Document viewer" in client.get("/").text


def test_alerts_filter_and_fold(client):
    j = client.get("/api/alerts?min_severity=critical").json()
    assert j["alerts"] and all(a["severity"] == "critical" for a in j["alerts"]) and j["folded"] == 2
    ids = {a["id"] for a in client.get("/api/alerts?limit=100").json()["alerts"]}
    assert "sec-veridian-8k-p3" not in ids
    assert {a["ticker"] for a in client.get("/api/alerts?ticker=mrbl").json()["alerts"]} == {"MRBL"}


def test_item_detail_and_404(client):
    d = client.get("/api/items/pr-veridian-p3").json()
    assert d["ticker"] == "VRDX" and d["extractions"] and d["spans"]
    assert client.get("/api/items/nope").status_code == 404


def test_stream_replays_in_time_order(client):
    body = client.get("/api/stream?delay=0").text
    ids = [json.loads(line[6:])["id"] for line in body.splitlines() if line.startswith("data: {") and line != "data: {}"]
    assert ids[0] == "pr-halcyon-hold" and len(ids) == len(store.RECORDS) and "event: end" in body


def test_ingest_ephemeral_and_validated(client):
    ok = client.post("/api/ingest", json={"text": "Orrin Cardio (ORRN) announced a Phase 2 trial of ORN-9 (n=80).", "published": "2026-06-01T00:00Z"})
    assert ok.status_code == 200 and ok.json()["ticker"] == "ORRN"
    assert "pasted" not in store.RECORDS
    assert client.post("/api/ingest", json={"text": "", "published": "2026-06-01"}).status_code == 422
    assert client.post("/api/ingest", json={"text": "x", "kind": "tweet"}).status_code == 422
    assert client.post("/api/ingest", json={"text": "x", "published": "soon"}).status_code == 422


def test_body_limit(client):
    assert client.post("/api/ingest", content="x" * 30000, headers={"content-type": "application/json"}).status_code == 413


def test_note_without_model_is_labelled_template(client):
    n = client.post("/api/items/pr-veridian-p3/note", json={"use_model": True}).json()
    assert n["tier"] == "template" and "Veridian" in n["note"]


def test_note_with_model_rejects_ungrounded(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    rec = store.RECORDS["pr-veridian-p3"]
    monkeypatch.setattr(llm, "call", lambda *a, **k: ("Enrolled 999 patients.", "fallback", "small model"))
    out = enrich.add_note(rec, True)
    assert out["rejected"] and out["tier"] == "template"
    monkeypatch.setattr(llm, "call", lambda *a, **k: ("Phase 3 win for lung cancer.", "fallback", "small model"))
    assert enrich.add_note(rec, True)["tier"] == "fallback"


def test_other_item_gets_suggestion_not_override(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    rec = store.RECORDS["pr-mirabel-site"]
    replies = iter([("Capacity expansion at Mirabel.", "fallback", ""), ("partnership", "fallback", "")])
    monkeypatch.setattr(llm, "call", lambda *a, **k: next(replies))
    out = enrich.add_note(rec, True)
    assert out["suggested_type"] == "partnership" and rec["event"] == "other"


def test_gateway_failure_falls_back(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")

    def boom(*a, **k):
        raise OSError("down")

    monkeypatch.setattr(llm, "call", boom)
    out = enrich.add_note(store.RECORDS["pr-veridian-p3"], True)
    assert out["tier"] == "template" and "gateway unavailable" in out["rejected"][0]


def test_mcp_roundtrip(client):
    assert rpc(client, "initialize").json()["result"]["serverInfo"]["name"] == "biotech-filing-alert-desk"
    assert {t["name"] for t in rpc(client, "tools/list").json()["result"]["tools"]} == {"search_alerts", "get_item", "resolve_entity"}
    r = rpc(client, "tools/call", {"name": "search_alerts", "arguments": {"min_severity": "critical"}}).json()["result"]
    assert not r["isError"] and json.loads(r["content"][0]["text"])["alerts"]
    r = rpc(client, "tools/call", {"name": "resolve_entity", "arguments": {"text": "Calder raised cash", "date": "2026-03-30"}}).json()["result"]
    assert json.loads(r["content"][0]["text"])["status"] == "ambiguous"
    assert rpc(client, "tools/call", {"name": "get_item", "arguments": {"id": "zzz"}}).json()["result"]["isError"]
    assert rpc(client, "nope").json()["error"]["code"] == -32601
    assert client.post("/mcp", json={"jsonrpc": "2.0", "method": "notifications/initialized"}).status_code == 202
    assert client.post("/mcp", content="{", headers={"content-type": "application/json"}).status_code == 400
