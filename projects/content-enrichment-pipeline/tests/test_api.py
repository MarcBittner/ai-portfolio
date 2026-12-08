import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from fastapi.testclient import TestClient

from contentops import api


class GW(BaseHTTPRequestHandler):
    tag, summary, tier = "packs", "Four of us walked with a rucksack each, 9 kg at most.", "fallback"

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("content-length", 0))))
        is_tag = "one word" in body["messages"][0]["content"]
        out = json.dumps({"choices": [{"message": {"content": type(self).tag if is_tag else type(self).summary}}],
                          "x_tier": type(self).tier, "x_label": "small CPU model"}).encode()
        self.send_response(200)
        self.send_header("content-type", "application/json")
        self.end_headers()
        self.wfile.write(out)

    def log_message(self, *a):
        pass


@pytest.fixture
def gw(monkeypatch):
    srv = HTTPServer(("127.0.0.1", 0), GW)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{srv.server_port}")
    GW.tag, GW.summary, GW.tier = "packs", "Four of us walked with a rucksack each, 9 kg at most.", "fallback"
    api.LAKES.clear()
    c = TestClient(api.app)
    c.headers["x-session"] = "test-session-2"
    yield c, GW
    srv.shutdown()


def test_health_page_and_session_required(client):
    assert client.get("/health").json()["status"] == "ok"
    assert "html" in client.get("/").headers["content-type"]
    assert TestClient(api.app).get("/api/state").status_code == 400


def test_save_enrich_preview_publish_delivery(client):
    r = client.post("/api/docs/take-back/save", json={}).json()
    assert r["trace"]["steps"] and r["trace"]["loop"]["skipped"]
    assert client.get("/api/docs/take-back/preview").json()["gate"] == []
    assert client.post("/api/docs/take-back/publish", json={"approved_by": ""}).status_code == 409
    assert client.get("/api/delivery").json()["published"] == []
    assert client.post("/api/docs/take-back/publish", json={"approved_by": "Ed"}).json()["published"] is True
    pub = client.get("/api/delivery").json()["published"]
    assert [p["id"] for p in pub] == ["take-back"]


def test_published_copy_is_frozen_until_republished(client):
    client.post("/api/docs/take-back/save", json={})
    client.post("/api/docs/take-back/publish", json={"approved_by": "Ed"})
    r = client.post("/api/docs/take-back/save", json={"fields": {"title": "Changed title for the take-back piece"}}).json()
    row = next(d for d in r["state"]["docs"] if d["id"] == "take-back")
    assert row["stale"] and client.get("/api/delivery").json()["published"][0]["channels"]["web"]["h1"].startswith("Our 2026")


def test_overclaim_blocked(client):
    client.post("/api/docs/overclaim/save", json={})
    r = client.post("/api/docs/overclaim/publish", json={"approved_by": "Ed"})
    assert r.status_code == 409 and any("claims" in x for x in r.json()["reasons"])


def test_create_validation_and_sessions_isolated(client):
    bad = client.post("/api/docs", json={"id": "x1", "doc": {"title": "t"}})
    assert bad.status_code == 422
    ok = client.post("/api/docs", json={"id": "new-one", "doc": {
        "title": "Repair a tent pole", "slug": "tent-pole", "category": "how-to",
        "body": "Splice the broken pole with a sleeve and tape it for the trip."}, "use_model": False})
    assert ok.status_code == 200 and "tags" in ok.json()["trace"]["steps"][0]["field"]
    other = TestClient(api.app)
    other.headers["x-session"] = "test-session-9"
    assert "new-one" not in [d["id"] for d in other.get("/api/state").json()["docs"]]
    assert client.post("/api/reset").status_code == 200
    assert "new-one" not in [d["id"] for d in client.get("/api/state").json()["docs"]]


def test_model_decides_tag_and_is_labelled(gw):
    c, g = gw
    r = c.post("/api/docs/rucksack-note/save", json={}).json()
    step = r["trace"]["steps"][0]
    assert step["source"] == "model" and step["tier"] == "fallback" and step["value"] == ["packs"]
    summ = r["trace"]["steps"][1]
    assert summ["source"] == "model"
    blocked = c.post("/api/docs/rucksack-note/publish", json={"approved_by": "Ed"})
    assert blocked.status_code == 409 and any("suggested by the model" in x for x in blocked.json()["reasons"])
    c.post("/api/docs/rucksack-note/save", json={"fields": {"tags": ["packs"]}})
    assert c.post("/api/docs/rucksack-note/publish", json={"approved_by": "Ed"}).json()["published"] is True


def test_model_junk_rejected(gw):
    c, g = gw
    g.tag, g.summary = "banana", "Walked 99 days."
    r = c.post("/api/docs/rucksack-note/save", json={}).json()
    assert r["trace"]["steps"][0]["source"] == "none"
    assert r["trace"]["steps"][1]["source"] == "extract" and "rejected" in r["trace"]["steps"][1]["note"]


def test_offline_tier_falls_back(gw):
    c, g = gw
    g.tier = "offline"
    r = c.post("/api/docs/rucksack-note/save", json={}).json()
    assert r["trace"]["steps"][0]["source"] == "none" and r["trace"]["steps"][1]["source"] == "extract"


def test_eval_pattern_and_errors(client):
    assert client.get("/api/eval").json()["gate"] is True
    assert client.get("/api/pattern").json()["schema"]["name"] == "article"
    assert client.get("/api/docs/nope").status_code == 404
    assert client.post("/api/docs/nope/save", json={}).status_code == 404
