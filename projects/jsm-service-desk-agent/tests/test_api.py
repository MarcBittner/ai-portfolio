import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from fastapi.testclient import TestClient

from jsm_agent import api


class _Gw(BaseHTTPRequestHandler):
    word = "incident"
    code = 200

    def do_POST(self):
        self.rfile.read(int(self.headers.get("content-length", 0)))
        body = json.dumps({"choices": [{"message": {"content": type(self).word}}], "x_tier": "fallback", "x_label": "small CPU model"}).encode()
        self.send_response(type(self).code)
        self.send_header("content-type", "application/json")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


@pytest.fixture
def gw(monkeypatch):
    srv = HTTPServer(("127.0.0.1", 0), _Gw)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{srv.server_port}")
    _Gw.word, _Gw.code = "incident", 200
    yield _Gw
    srv.shutdown()


@pytest.fixture
def client():
    c = TestClient(api.app)
    c.post("/api/reset")
    return c


def test_health(client):
    assert client.get("/health").json()["ok"] is True
    assert "JSM service desk agent" in client.get("/").text


def test_offline_is_labelled(client, monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    d = client.post("/api/triage", json={"text": "The VPN is down for everyone today", "reporter": "alice"}).json()
    a = client.post(f"/api/tickets/{d['id']}/ai").json()
    assert a["opinion"]["tier"] == "offline" and a["reply"]["tier"] == "offline" and "template" in a["reply"]["label"]


def test_second_opinion_disagreement_does_not_change_routing(client, gw):
    gw.word = "change"
    d = client.post("/api/triage", json={"text": "The VPN is down for everyone today", "reporter": "alice"}).json()
    a = client.post(f"/api/tickets/{d['id']}/ai").json()
    assert a["opinion"]["model_type"] == "change" and a["opinion"]["agrees"] is False
    assert d["triage"]["type"] == "incident"
    assert a["reply"]["tier"] == "fallback"


def test_gateway_429_falls_back(client, gw):
    gw.code = 429
    d = client.post("/api/triage", json={"text": "I lost my phone, how do I reset my Okta MFA?"}).json()
    a = client.post(f"/api/tickets/{d['id']}/ai").json()
    assert a["reply"]["tier"] == "offline" and "KB-101" in a["reply"]["text"]


def test_approval_endpoint(client):
    d = client.post("/api/triage", json={"text": "Schedule a change to modify the workflow in Jira, add an approval step", "reporter": "dana"}).json()
    assert client.post(f"/api/tickets/{d['id']}/approval", json={"approver": "dana"}).status_code == 403
    assert client.post(f"/api/tickets/{d['id']}/approval", json={"approver": "randy"}).status_code == 200
    assert client.post("/api/tickets/SD-1/approval", json={"approver": "randy"}).status_code == 404


def test_input_validation(client):
    assert client.post("/api/triage", json={"text": "x"}).status_code == 422
    assert client.get("/api/eval").json()["accuracy"]["priority"] == 1.0
    assert client.get("/api/assets/audit").json()["count"] >= 5
