import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from wealth_agent.agent import Agent
from wealth_agent.skills import PACKS
from wealth_agent.store import Store


class Gateway(BaseHTTPRequestHandler):
    tier = "fallback"
    reply = "plan"

    def do_POST(self):
        self.rfile.read(int(self.headers.get("content-length", 0)))
        text = {"plan": "harvest", "good": "Saving about $2,997 in tax.", "bad": "You save $9,999 in tax."}
        body = json.dumps({"model": "qwen2.5-3b", "x_tier": type(self).tier, "x_label": "small CPU model",
                           "choices": [{"message": {"content": text[type(self).reply]}}]}).encode()
        self.send_response(200)
        self.send_header("content-type", "application/json")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


@pytest.fixture
def gateway(monkeypatch):
    srv = HTTPServer(("127.0.0.1", 0), Gateway)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{srv.server_port}")
    Gateway.tier = "fallback"
    yield Gateway
    srv.shutdown()


def _run():
    a = Agent(Store(), use_llm=True)
    r = a.create(question="Which losses can we harvest?", household="calder", principal="adv-1",
                 skills=PACKS["v2"])
    return a.execute(r["id"])


def test_model_numbers_are_verified_against_code(gateway):
    gateway.reply = "good"
    n = _run()["final"]["narration"]
    assert n["accepted"] and n["tier"] == "fallback" and n["label"] == "small CPU model"
    gateway.reply = "bad"
    n = _run()["final"]["narration"]
    assert not n["accepted"] and "9999" in n["rejected_numbers"]


def test_plan_step_is_labelled_with_the_tier_and_code_wins_on_disagreement(gateway):
    gateway.reply = "plan"
    r = _run()
    assert r["steps"][0]["tier"] == "fallback" and "agreed" in r["steps"][0]["result"]["note"]


def test_offline_gateway_tier_means_no_model(gateway):
    gateway.tier = "offline"
    r = _run()
    assert r["final"]["narration"] is None and r["steps"][0]["tier"] == "offline"
