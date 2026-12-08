import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from fastapi.testclient import TestClient

from ingestdesk import api


class GW(BaseHTTPRequestHandler):
    sem, ask, tier = "force", "Does wheel_odom.csv count from robot boot, and which log line gives the boot time?", "fallback"

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("content-length", 0))))
        is_sem = "sensor-log column" in body["messages"][0]["content"]
        out = json.dumps({"choices": [{"message": {"content": type(self).sem if is_sem else type(self).ask}}],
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
    GW.sem, GW.ask, GW.tier = "force", "Does wheel_odom.csv count from robot boot, and which log line gives the boot time?", "fallback"
    yield TestClient(api.app), GW
    srv.shutdown()


def test_health_page_bundle(client):
    assert client.get("/health").json()["status"] == "ok"
    assert "html" in client.get("/").headers["content-type"]
    assert len(client.get("/api/bundle").json()["files"]) == 5


def test_analyze_default_bundle_without_model(client):
    r = client.post("/api/analyze", json={"use_model": True}).json()
    assert len(r["profiles"]) == 5 and r["model_calls"] == [] and r["model"] is False
    ft = next(c for s in r["plan"]["streams"] for c in s["columns"] if c["column"] == "wrench_fz")
    assert ft["source"] == "unmapped"


def test_analyze_custom_file_and_errors(client):
    ok = client.post("/api/analyze", json={"files": [{"name": "x.csv", "text": "t_s,v\n1700000000,1\n1700000001,2\n1700000002,3\n"}]})
    assert ok.status_code == 200 and ok.json()["profiles"][0]["time"]["unit"] == "s"
    assert client.post("/api/analyze", json={"files": [{"name": "x.bin", "text": "zz"}]}).status_code == 422
    assert client.post("/api/analyze", content=b"x" * 500_000, headers={"content-length": "500000"}).status_code == 413


def test_model_semantic_accepted_and_labelled(gw):
    c, _ = gw
    r = c.post("/api/analyze", json={}).json()
    call = r["model_calls"][0]
    assert call["ok"] and call["tier"] == "fallback" and call["label"]
    ft = next(c for s in r["plan"]["streams"] for c in s["columns"] if c["column"] == "wrench_fz")
    assert (ft["semantic"], ft["source"]) == ("force", "model")


def test_model_semantic_rejected_when_off_list(gw):
    c, g = gw
    g.sem = "banana"
    r = c.post("/api/analyze", json={}).json()
    ft = next(c for s in r["plan"]["streams"] for c in s["columns"] if c["column"] == "wrench_fz")
    assert not r["model_calls"][0]["ok"] and ft["source"] == "unmapped"


def test_questions_model_checked_with_template_fallback(gw):
    c, g = gw
    qs = c.post("/api/questions", json={}).json()["questions"]
    assert qs[0]["kind"] == "no_anchor" and qs[0]["source"] == "model" and qs[0]["tier"] == "fallback"
    assert qs[1]["source"] == "template" and "rejected" in qs[1]["model_note"]
    g.ask = "Why?"
    assert all(q["source"] == "template" for q in c.post("/api/questions", json={}).json()["questions"])


def test_questions_without_model(client):
    qs = client.post("/api/questions", json={}).json()
    assert qs["model"] is False and qs["questions"] and all(q["source"] == "template" for q in qs["questions"])


def test_eval_endpoint(client):
    assert client.get("/api/eval").json()["gate"] is True
