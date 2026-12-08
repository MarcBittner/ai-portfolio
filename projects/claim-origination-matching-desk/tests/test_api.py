import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from fastapi.testclient import TestClient

from claimdesk import api

client = TestClient(api.app)


def test_health_and_index():
    assert client.get("/health").json()["status"] == "ok"
    assert "Claim origination" in client.get("/").text


def test_origin_run_and_decide_flow(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    r = client.post("/origin/run", json={"notice_id": "N-01"}).json()
    assert r["status"] == "pending_review" and r["memo"]["source"] == "template"
    d = client.post(f"/cases/{r['id']}/decide", json={"approve": True}).json()
    assert d["status"] == "opened"
    assert client.post(f"/cases/{r['id']}/decide", json={"approve": True}).status_code == 409
    assert client.get("/audit").json()["valid"]


def test_declined_case_cannot_be_decided():
    r = client.post("/origin/run", json={"notice_id": "N-02"}).json()
    assert r["status"] == "auto_declined" and "no model call" in r["memo"]["note"]
    assert client.post(f"/cases/{r['id']}/decide", json={"approve": True}).status_code == 409


def test_bad_inputs():
    assert client.post("/origin/run", json={}).status_code == 422
    assert client.post("/origin/run", json={"notice_id": "N-99"}).status_code == 404
    assert client.post("/match", json={"person_id": "P-1", "granted": ["dna"]}).status_code == 422
    assert client.post("/match", json={"person_id": "P-9", "granted": []}).status_code == 404


def test_pasted_text():
    r = client.post("/origin/run", json={"text": "Update: we changed our logo."}).json()
    assert r["case"]["verdict"] == "decline"


def test_match_endpoint_logs_and_locks():
    m = client.post("/match", json={"person_id": "P-2", "granted": ["account_list"],
                                    "use_llm": False}).json()
    assert [e["source"] for e in m["access_log"]] == ["account_list"]
    assert any(r["status"] == "locked" for r in m["results"])


class _Gw(BaseHTTPRequestHandler):
    reply = "Referred under [A1] for 48,000 people."
    tier = "fallback"

    def do_POST(self):
        self.rfile.read(int(self.headers.get("content-length", 0)))
        body = json.dumps({"model": "qwen", "x_tier": type(self).tier, "x_label": "small CPU model",
                           "choices": [{"message": {"content": type(self).reply}}]}).encode()
        self.send_response(200)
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
    yield _Gw
    srv.shutdown()


def test_model_memo_is_labelled_with_its_tier(gw):
    r = client.post("/origin/run", json={"notice_id": "N-01"}).json()
    assert r["memo"]["source"] == "model"
    assert "fallback model (small CPU model)" in r["memo"]["note"]


def test_bad_model_output_is_rejected(gw):
    gw.reply = "Cited [A5] and 12345 people."
    r = client.post("/origin/run", json={"notice_id": "N-01"}).json()
    assert r["memo"]["source"] == "template" and "rejected" in r["memo"]["note"]
    gw.reply = "Referred under [A1] for 48,000 people."


def test_offline_tier_falls_back_to_template(gw):
    gw.tier = "offline"
    r = client.post("/origin/run", json={"notice_id": "N-01"}).json()
    assert r["memo"]["source"] == "template"
    gw.tier = "fallback"


def test_busy_gateway_is_retried(monkeypatch):
    from claimdesk import llm

    calls = {"n": 0}

    class H(_Gw):
        def do_POST(self):
            calls["n"] += 1
            if calls["n"] == 1:
                self.rfile.read(int(self.headers.get("content-length", 0)))
                self.send_response(429)
                self.end_headers()
                self.wfile.write(b'{"error": {"retry_after": 0, "retryable": true}}')
            else:
                super().do_POST()

    srv = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{srv.server_port}")
    r = llm.chat("s", "u")
    srv.shutdown()
    assert r is not None and r.tier == "fallback" and calls["n"] == 2
