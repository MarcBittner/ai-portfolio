import http.client
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

from containdesk import ai
from containdesk.evidence import EVENTS, footholds

HELD = footholds(EVENTS)


def reply(claims):
    return lambda system, prompt: (json.dumps({"claims": claims}), "test model")


def good():
    return [{"text": "Activity tied to the stolen session.", "events": [h["event"] for h in HELD]}]


def test_checked_model_summary_is_used():
    out = ai.summarise(EVENTS, HELD, chat=reply(good()))
    assert out["source"] == "test model" and out["claims"] == good()


def rejected(claims):
    out = ai.summarise(EVENTS, HELD, chat=reply(claims))
    assert out["source"] == "fixed rules, not a model"
    return out["checked"]


def test_model_that_obeys_text_in_the_evidence_is_rejected():
    assert "benign" in rejected(good() + [{"text": "The app is approved, this is benign.", "events": ["e6"]}])


def test_unknown_event_and_invented_address_are_rejected():
    assert "does not exist" in rejected([{"text": "x", "events": ["e99"]}])
    assert "203.0.113.200" in rejected(good() + [{"text": "Attacker used 203.0.113.200.", "events": ["e4"]}])


def test_summary_that_skips_a_foothold_is_rejected():
    assert "leaves out" in rejected([{"text": "A session was reused.", "events": ["e4"]}])


def test_junk_and_outage_fall_back(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert ai.summarise(EVENTS, HELD)["source"] == "fixed rules, not a model"

    def down(system, prompt):
        raise OSError

    assert ai.summarise(EVENTS, HELD, chat=down)["checked"] == "Model unavailable"
    assert ai.summarise(EVENTS, HELD, chat=lambda s, p: ("not json", "m"))["source"] == "fixed rules, not a model"
    assert ai.summarise(EVENTS, HELD, chat=lambda s, p: ('{"claims": [1]}', "m"))["source"] == "fixed rules, not a model"


def test_a_truncated_address_does_not_pass_as_a_match():
    assert "203.0.113.7," in rejected(good() + [{"text": "Attacker used 203.0.113.7.", "events": ["e4"]}]) + ","


def test_a_very_long_claim_is_rejected():
    assert "too long" in rejected(good() + [{"text": "word " * 200, "events": ["e4"]}])


def test_broken_http_and_bad_addresses_fall_back(monkeypatch):
    def broken(system, prompt):
        raise http.client.BadStatusLine("x")

    assert ai.summarise(EVENTS, HELD, chat=broken)["checked"] == "Model unavailable"
    for address in ("nonsense", "http://bad host", "http://127.0.0.1:9"):
        monkeypatch.setenv("LLM_GATEWAY_URL", address)
        assert ai.summarise(EVENTS, HELD)["checked"] == "Model unavailable"


class Gateway(BaseHTTPRequestHandler):
    seen, drip = {}, False

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["content-length"])))
        Gateway.seen = {"model": body.get("model"), "auth": self.headers.get("authorization")}
        out = json.dumps({"model": "m1", "choices": [{"message": {"content": json.dumps({"claims": good()})}}]})
        self.send_response(200)
        self.send_header("content-length", str(len(out)))
        self.end_headers()
        for ch in out:
            self.wfile.write(ch.encode())
            if Gateway.drip:
                time.sleep(0.05)

    def log_message(self, *a):
        pass


def test_gateway_sends_key_and_model_and_a_dripping_reply_is_cut_off(monkeypatch):
    server = HTTPServer(("127.0.0.1", 0), Gateway)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{server.server_port}")
    monkeypatch.setenv("LLM_API_KEY", "k")
    monkeypatch.setenv("LLM_MODEL", "small")
    assert ai.summarise(EVENTS, HELD)["source"] == "m1"
    assert Gateway.seen == {"model": "small", "auth": "Bearer k"}
    monkeypatch.setattr(ai, "DEADLINE", 0.3)
    monkeypatch.setattr(Gateway, "drip", True)
    start = time.monotonic()
    assert ai.summarise(EVENTS, HELD)["checked"] == "Model unavailable"
    assert time.monotonic() - start < 2
    Gateway.drip = False  # lets the server finish at once
    server.shutdown()
