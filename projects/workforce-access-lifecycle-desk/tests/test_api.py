import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from fastapi.testclient import TestClient

from wald import api


class _Gw(BaseHTTPRequestHandler):
    word = "onboarding"
    code = 200

    def do_POST(self):
        self.rfile.read(int(self.headers.get("content-length", 0)))
        body = json.dumps({"choices": [{"message": {"content": type(self).word}}],
                           "x_tier": "fallback", "x_label": "small CPU model"}).encode()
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
    _Gw.word, _Gw.code = "onboarding", 200
    yield _Gw
    srv.shutdown()


@pytest.fixture
def client(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    c = TestClient(api.app)
    c.post("/api/reset")
    return c


def test_health_and_index(client):
    assert client.get("/health").json()["ok"]
    assert "Workforce access lifecycle desk" in client.get("/").text


def test_every_sample_opens(client):
    for s in client.get("/api/samples").json():
        r = client.post("/api/tickets", json={"text": s["text"], "requester": s["requester"]})
        assert r.status_code == 200 and r.json()["state"] != "needs info", s["id"]


def test_ai_offline_is_labelled_template(client):
    t = client.post("/api/tickets", json={"text": "Tomas is leaving today", "requester": "rhea"}).json()
    r = client.post(f"/api/tickets/{t['id']}/ai").json()
    assert r["opinion"]["tier"] == "offline" and r["explanation"]["tier"] == "offline"
    assert "leave" in r["explanation"]["text"]


def test_ai_with_gateway_flags_disagreement(client, gw):
    gw.word = "incident"
    t = client.post("/api/tickets", json={"text": "Tomas is leaving today", "requester": "rhea"}).json()
    r = client.post(f"/api/tickets/{t['id']}/ai").json()
    assert r["opinion"]["model_kind"] == "incident" and r["opinion"]["agrees"] is False
    assert r["explanation"]["tier"] == "fallback"


def test_gateway_429_falls_back_with_label(client, gw):
    gw.code = 429
    t = client.post("/api/tickets", json={"text": "Tomas is leaving today", "requester": "rhea"}).json()
    r = client.post(f"/api/tickets/{t['id']}/ai").json()
    assert "rate limit" in r["explanation"]["label"]


def test_incident_explanation_rejects_unknown_event_ids(client, gw):
    gw.word = "Caused by E99."
    r = client.post("/api/incidents/sso-device-trust/analyze").json()
    assert r["explanation"]["tier"] == "offline" and "unknown event" in r["explanation"]["label"]


def test_incident_without_cause_rejects_model_claiming_one(client, gw):
    gw.word = "The outage was caused by the Zoom update."
    r = client.post("/api/incidents/calendar-sync-slow/analyze").json()
    assert r["analysis"]["root_cause"] is None and r["explanation"]["tier"] == "offline"


def test_decide_http_codes(client):
    t = client.post("/api/tickets", json={"text": "Omar needs admin on AWS production", "requester": "omar"}).json()
    assert client.post(f"/api/tickets/{t['id']}/decide", json={"approver": "omar"}).status_code == 403
    assert client.post(f"/api/tickets/{t['id']}/decide", json={"approver": "dana"}).status_code == 200
    assert client.post("/api/tickets/R99/decide", json={"approver": "dana"}).status_code == 404
    assert client.get("/api/tickets").json()["audit"]


def test_audit_and_eval_endpoints(client):
    assert client.get("/api/audit").json()["summary"]["total"] >= 9
    assert client.get("/api/eval").json()["pass"]
    assert client.post("/api/incidents/nope/analyze").status_code == 404


def test_model_cannot_claim_a_pending_approval(client, gw):
    gw.word = "The request to access production has been approved."
    t = client.post("/api/tickets", json={"text": "Omar needs admin on AWS production", "requester": "omar"}).json()
    r = client.post(f"/api/tickets/{t['id']}/ai").json()
    assert r["explanation"]["tier"] == "offline" and "approval" in r["explanation"]["label"]
    assert "approved" not in r["explanation"]["text"]
