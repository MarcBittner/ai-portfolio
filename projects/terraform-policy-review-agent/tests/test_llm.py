import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from tfpolicy import llm

FACTS = {"port": 22, "cidr": "0.0.0.0/0"}


class _GW(BaseHTTPRequestHandler):
    reply, tier = "Port 22 is open to the internet.", "fallback"

    def do_POST(self):
        self.rfile.read(int(self.headers.get("content-length", 0)))
        body = json.dumps({"choices": [{"message": {"content": type(self).reply}}],
                           "x_tier": type(self).tier, "x_label": "small CPU model"}).encode()
        self.send_response(200)
        self.send_header("content-type", "application/json")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


@pytest.fixture
def gateway(monkeypatch):
    srv = HTTPServer(("127.0.0.1", 0), _GW)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{srv.server_port}")
    _GW.reply, _GW.tier = "Port 22 is open to the internet.", "fallback"
    yield _GW
    srv.shutdown()


def go():
    return llm.explain("Security group opens an admin port", "aws_security_group.bastion", FACTS, 0)


def test_no_gateway_uses_template(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    out = go()
    assert out.tier == "offline" and "aws_security_group.bastion" in out.text


def test_grounded_reply_is_shown_with_its_tier(gateway):
    out = go()
    assert out.text == gateway.reply and out.tier == "fallback" and out.grounded


def test_invented_number_is_rejected(gateway):
    gateway.reply = "Port 8080 and 99 hosts are exposed."
    out = go()
    assert not out.grounded and "rejected" in out.label and "aws_security_group.bastion" in out.text


def test_offline_tier_label(gateway):
    gateway.tier = "offline"
    assert go().tier == "offline"


def test_unreachable_gateway_falls_back(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    assert go().tier == "offline"
