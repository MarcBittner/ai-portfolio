import re
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from fastapi.testclient import TestClient

from callrecovery import speech
from callrecovery.api import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


def place(policy="keyed", fault="outage", step="issue_refund"):
    return client.post("/api/calls", json={"policy": policy, "fault": fault, "fault_step": step})


def test_outage_then_reconcile_with_424_while_still_down():
    call = place().json()
    assert call["pending"] == "issue_refund" and call["line_source"] == "rule"
    url = f"/api/calls/{call['id']}/reconcile"
    assert client.post(url, json={"order_system_up": False}).status_code == 424
    done = client.post(url, json={"order_system_up": True}).json()
    assert done["pending"] is None and done["ledger"]["issue_refund"] == 1
    assert client.post(url, json={"order_system_up": True}).status_code == 409


def test_bad_input_reset_and_health():
    assert place(policy="yolo").status_code == 422
    call = place().json()
    other = place().json()
    client.post("/api/reset", json={"call_id": call["id"]})
    assert client.post(f"/api/calls/{call['id']}/reconcile", json={"order_system_up": True}).status_code == 404
    assert client.post(f"/api/calls/{other['id']}/reconcile", json={"order_system_up": True}).status_code == 200
    assert client.get("/health").status_code == 200
    assert client.get("/").status_code == 200


@pytest.mark.parametrize("reply,confirmed,reason", [
    ("Your $84.00 refund has been issued.", False, "claims the refund happened"),
    ("I can't confirm it yet, but your refund is on its way.", False, "claims the refund happened"),
    ("I could not confirm your refund. A person will follow up.", False, ""),
    ("Your refund of $48.00 is on its way.", True, "wrong amount"),
    ("Your refund of $84.00 will arrive in 3 days.", True, "promises a time"),
    ("Your refund of $84.00 is on its way.", True, ""),
    ("I can't confirm your $84.00 refund.", True, "denies a confirmed refund"),
    ("Your refund of $84.00 is on its way, within a week.", True, "promises a time"),
    ("Your refund of $84.00 arrives by Friday.", True, "promises a time"),
    ("Your refund of $84.00 is on its way, all 90 dollars of it.", True, "wrong amount"),
    ("I can't confirm it yet. Your money is back on your card.", False, "claims the refund happened"),
    ("I can't confirm that, the refund of $84.00 is on its way.", False, "claims the refund happened"),
    ("I can't confirm that refund yet, so a person will finish it.", False, ""),
])
def test_guard(reply, confirmed, reason):
    assert speech.problem(reply, confirmed) == reason


def test_model_line_is_used_only_when_it_passes(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://model.invalid")
    monkeypatch.setattr(speech, "gateway", lambda s, p: "All done, your refund has been processed!")
    call = place().json()
    assert call["line_source"] == "rule" and "claims the refund happened" in call["line_note"]
    monkeypatch.setattr(speech, "gateway", lambda s, p: "I can't confirm that refund yet, so a person will finish it.")
    call = place().json()
    assert call["line_source"] == "model"
    assert any("a person will finish it" in e["text"] for e in call["events"])


def test_model_down_falls_back(monkeypatch):
    def boom(s, p):
        raise OSError("down")
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://model.invalid")
    monkeypatch.setattr(speech, "gateway", boom)
    call = place().json()
    assert call["line_source"] == "rule" and call["line_note"] == "Model unavailable"


def test_call_ids_cannot_be_mistaken_for_another_visitors_call_after_a_restart():
    a, b = place().json()["id"], place().json()["id"]
    assert a != b and re.fullmatch(r"[0-9a-f]{16}", a)


def test_model_does_not_reword_a_line_that_says_it_failed(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://model.invalid")
    monkeypatch.setattr(speech, "gateway", lambda s, p: "I can't confirm that refund yet.")
    call = place(policy="retry").json()
    assert call["verdict"]["untrue"] == ["issue_refund"] and call["line_source"] == "rule"
    assert any("didn't go through" in e["text"] for e in call["events"])


@pytest.mark.parametrize("url", ["http://127.0.0.1:1", "http://bad host", "http://127.0.0.1:port", "nonsense"])
def test_wrong_model_address_falls_back(monkeypatch, url):
    monkeypatch.setenv("LLM_GATEWAY_URL", url)
    assert place().json()["line_note"] == "Model unavailable"


def test_a_model_that_trickles_its_answer_is_cut_off(monkeypatch):
    class Slow(BaseHTTPRequestHandler):
        def do_POST(self):
            self.send_response(200)
            self.end_headers()
            try:
                for _ in range(20):
                    self.wfile.write(b" ")
                    self.wfile.flush()
                    time.sleep(0.1)
            except OSError:
                pass

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Slow)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{server.server_port}")
    monkeypatch.setattr(speech, "WAIT_S", 0.3, raising=False)
    start = time.monotonic()
    call = place().json()
    took = time.monotonic() - start
    server.shutdown()
    assert call["line_source"] == "rule" and took < 1.5
