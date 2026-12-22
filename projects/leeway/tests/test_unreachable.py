"""A provider that hangs, as opposed to one that refuses, must still end in the stored answer quickly."""
import json
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from leeway import ask, llm

STORED = {"d|t": {"proposal": {"key": "", "phrases": ["receipt"], "effect": "require"}, "date": "2026-01-01", "model": "m", "answer": "a"}}
STATE = {"dataset": "d", "type": "t", "prompt": "p", "visitor": "v"}


@pytest.fixture(autouse=True)
def key(monkeypatch):
    monkeypatch.setattr(llm, "PROVIDER", "anthropic")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "not-a-key")
    for name in ("ANTHROPIC_API_URL", "ANTHROPIC_BASE_URL", "HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy"):
        monkeypatch.delenv(name, raising=False)


def propose(tmp_path):
    budget = llm.Budget(tmp_path / "calls.json")
    started = time.monotonic()
    out = ask.Loop(None, budget, STORED)._propose(STATE)
    return out, time.monotonic() - started, budget


def stored_in_time(tmp_path):
    out, seconds, budget = propose(tmp_path)
    assert out["source"]["live"] is False
    assert seconds < 8, seconds
    assert budget.state()["used_today"] == 0 and not budget.visitors["v"]


def test_address_that_drops_packets(tmp_path, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "http://10.255.255.1")
    stored_in_time(tmp_path)


def test_name_lookup_that_hangs(tmp_path, monkeypatch):
    release = threading.Event()

    def hang(*args, **kwargs):
        release.wait(60)
        raise socket.gaierror("lookup timed out")

    monkeypatch.setattr(socket, "getaddrinfo", hang)
    try:
        stored_in_time(tmp_path)
    finally:
        release.set()


def test_slow_model_is_not_cut_off_by_the_connect_limit(tmp_path, monkeypatch):
    answer = {"question": "q", "key": "", "answer": "yes", "phrases": ["receipt"], "effect": "require", "note": "n"}

    class Slow(BaseHTTPRequestHandler):
        def do_POST(self):
            self.rfile.read(int(self.headers["content-length"]))
            threading.Event().wait(0.6)
            body = json.dumps({"id": "msg_1", "type": "message", "role": "assistant", "model": llm.MODEL, "stop_reason": "end_turn",
                               "content": [{"type": "text", "text": json.dumps(answer)}], "usage": {"input_tokens": 1, "output_tokens": 1}}).encode()
            self.send_response(200)
            self.send_header("content-type", "application/json")
            self.send_header("content-length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    server = ThreadingHTTPServer(("127.0.0.1", 0), Slow)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setattr(llm, "CONNECT_LIMIT", 0.2, raising=False)
    monkeypatch.setenv("ANTHROPIC_BASE_URL", f"http://127.0.0.1:{server.server_port}")
    try:
        out, _, budget = propose(tmp_path)
    finally:
        server.shutdown()
    assert out["source"]["live"] is True, out["source"]
    assert budget.state()["used_today"] == 1
