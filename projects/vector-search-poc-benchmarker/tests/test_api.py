import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from fastapi.testclient import TestClient

from vsbench.api import app


@pytest.fixture(autouse=True)
def _offline(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


client = TestClient(app)


def test_health_and_page():
    assert client.get("/health").json()["status"] == "ok"
    html = client.get("/").text
    assert "vector-search-poc-benchmarker" in html and "Try this" in html


def test_prospects_lists_three_with_notes():
    d = client.get("/prospects").json()
    assert [p["id"] for p in d["prospects"]] == ["helpdesk-kb", "contract-clauses", "retail-catalog"]
    assert all("Call notes" in p["notes"] for p in d["prospects"])
    assert d["gateway"] is False


def test_analyze_and_recommend_and_fix():
    a = client.post("/analyze", json={"prospect": "retail-catalog"}).json()
    assert a["findings"][0]["code"] == "metadata_drift"
    assert all(r["source"] for r in a["risks"])
    r = client.post("/recommend", json={"prospect": "helpdesk-kb"}).json()
    assert r["status"] == "READY" and len(r["benchmark"]["designs"]) == 24
    f = client.post("/fix", json={"prospect": "retail-catalog", "code": "metadata_drift"}).json()
    assert f["after"]["status"] == "READY"


def test_errors():
    assert client.post("/analyze", json={"prospect": "nope"}).status_code == 404
    assert client.post("/fix", json={"prospect": "helpdesk-kb"}).status_code == 422


def test_eval_gates_pass():
    e = client.get("/eval").json()
    assert e["passed"] and len(e["cases"]) == 12
    assert all(c["recall"] == 1.0 and c["precision"] == 1.0 for c in e["classes"])


class _Gateway(BaseHTTPRequestHandler):
    def do_POST(self):
        self.rfile.read(int(self.headers.get("content-length", 0)))
        text = '{"pick": "c80-sq8-pre", "reason": "Cheapest design that meets the targets."}'
        body = json.dumps({"model": "qwen2.5-3b-instruct", "x_tier": "fallback",
                           "x_label": "small CPU model",
                           "choices": [{"message": {"content": text}}]}).encode()
        self.send_response(200)
        self.send_header("content-type", "application/json")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


def test_gateway_tier_is_labelled(monkeypatch):
    srv = HTTPServer(("127.0.0.1", 0), _Gateway)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{srv.server_port}")
    r = client.post("/recommend", json={"prospect": "helpdesk-kb", "use_model": True}).json()
    assert "small CPU model" in r["plan"]["source"]
    assert "small CPU model" in r["analysis"]["requirements"]["source"] or "rejected" in \
        r["analysis"]["requirements"]["source"]
    srv.shutdown()
