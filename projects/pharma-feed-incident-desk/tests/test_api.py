import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from fastapi.testclient import TestClient

from feed_desk import api, samples


class _Gw(BaseHTTPRequestHandler):
    reply = "We held your file and will respond within 7 minutes."
    code = 200

    def do_POST(self):
        self.rfile.read(int(self.headers.get("content-length", 0)))
        body = json.dumps({"choices": [{"message": {"content": type(self).reply}}], "x_tier": "fallback", "x_label": "small CPU model"}).encode()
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
    _Gw.reply, _Gw.code = "We held your file and will respond within 7 minutes.", 200
    yield _Gw
    srv.shutdown()


@pytest.fixture
def client():
    c = TestClient(api.app)
    c.post("/api/reset")
    return c


def body(smp):
    return {"feed": smp["feed"], "tier": smp["tier"], "text": smp["text"]}


def test_health_and_samples(client):
    assert client.get("/health").json()["ok"]
    assert len(client.get("/api/samples").json()) == len(samples.SAMPLES)


def test_validate_each_sample_expected_priority(client):
    want = {"clean": "P4", "drift": "P2", "volume": "P2", "phi": "P1", "codes": "P3", "replay": "P3", "empty": "P1"}
    for s in samples.SAMPLES:
        assert client.post("/api/validate", json=body(s)).json()["priority"] == want[s["id"]]


def test_unknown_feed_rejected(client):
    assert client.post("/api/validate", json={"feed": "nope", "text": ""}).status_code == 422


def test_narrate_offline_labelled_template(client, monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    r = client.post("/api/narrate", json=body(samples.SAMPLES[3])).json()
    assert r["customer_update"]["tier"] == "offline" and "no gateway" in r["customer_update"]["label"]


def test_narrate_model_text_labelled(client, gw):
    r = client.post("/api/narrate", json=body(samples.SAMPLES[3])).json()
    assert r["customer_update"]["tier"] == "fallback" and r["rca"]["tier"] == "rules"


def test_narrate_rejects_invented_number(client, gw):
    gw.reply = "We will fix it in 4242 minutes."
    r = client.post("/api/narrate", json=body(samples.SAMPLES[3])).json()
    assert r["customer_update"]["tier"] == "offline" and "number" in r["customer_update"]["label"]


def test_session_incident_enters_metrics(client):
    before = client.get("/api/metrics").json()["incidents"]
    client.post("/api/validate", json=body(samples.SAMPLES[3]))
    assert client.get("/api/metrics").json()["incidents"] == before + 1
    client.post("/api/validate", json=body(samples.SAMPLES[0]))
    assert client.get("/api/metrics").json()["incidents"] == before + 1


def test_eval_endpoint(client):
    assert client.get("/api/eval").json()["accuracy"]["priority"] == 1.0
