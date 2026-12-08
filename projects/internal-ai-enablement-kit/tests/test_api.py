import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from fastapi.testclient import TestClient

from enablement_kit import api, llm
from enablement_kit.engine import Platform

SUP = ["support:read", "support:write", "payments:refund"]


@pytest.fixture
def client():
    api.platform = Platform()
    return TestClient(api.app)


def test_health_and_index(client):
    assert client.get("/health").json()["status"] == "ok"
    assert "Internal AI enablement kit" in client.get("/").text


def test_trace_is_ordered_with_validated_args(client):
    r = client.post("/api/runs", json={"task": "Refund order A-1042", "principal": "s", "scopes": SUP}).json()
    assert [s["i"] for s in r["trace"]] == [0, 1]
    assert r["trace"][1]["status"] == "held" and r["status"] == "awaiting_approval"


def test_decide_then_double_decide_is_409(client):
    r = client.post("/api/runs", json={"task": "Refund order A-1042", "principal": "s", "scopes": SUP}).json()
    assert client.post(f"/api/runs/{r['id']}/decide", json={"approve": True}).status_code == 200
    assert client.post(f"/api/runs/{r['id']}/decide", json={"approve": True}).status_code == 409
    assert sum(e["tool"] == "payments.issue_refund" for e in client.get("/api/ledger").json()) == 1


def test_resume_over_http(client):
    r = client.post("/api/runs", json={"task": "Onboard candidate C-9", "principal": "r",
                                       "scopes": ["ats:write"], "crash_after": 2}).json()
    assert r["status"] == "crashed"
    assert client.post(f"/api/runs/{r['id']}/resume").json()["status"] == "done"
    assert len(client.get("/api/ledger").json()) == 3
    assert len(client.get(f"/api/ledger?run={r['id']}").json()) == 3
    assert client.get("/api/ledger?run=r99").json() == []
    assert client.post(f"/api/runs/{r['id']}/resume").status_code == 409


def test_eval_endpoint_policy_changes_gate_without_touching_runs(client):
    assert client.get("/api/eval").json()["pass"]
    bad = client.post("/api/eval", json={"approval_gate": False}).json()
    assert not bad["pass"]
    assert client.get("/api/eval").json()["pass"]


def test_catalogue_dashboard_and_request(client):
    cat = {s["name"]: s for s in client.get("/api/catalogue").json()}
    assert not cat["slack.notify"]["admitted"] and cat["payments.issue_refund"]["eval"]["total"] >= 2
    assert client.post("/api/skills/request", json={"skill": "slack.notify"}).json()["admitted"]
    client.post("/api/runs", json={"task": "List sales expense reports over $500", "principal": "f",
                                   "scopes": ["expenses:read"]})
    d = client.get("/api/dashboard").json()
    assert d["calls"] == 1 and d["spend"] > 0


class _GW(BaseHTTPRequestHandler):
    text = "Three reports total $2645.00."

    def do_POST(self):
        self.rfile.read(int(self.headers.get("content-length", 0)))
        body = json.dumps({"choices": [{"message": {"content": type(self).text}}],
                           "x_tier": "fallback", "x_label": "small CPU model"}).encode()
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
    yield _GW
    srv.shutdown()


def test_narration_labels_tier_and_keeps_checked_text(gateway):
    r = llm.narrate("3 reports, total $2645.00.")
    assert r["tier"] == "fallback" and r["verified"] and "small CPU model" in r["label"]


def test_narration_discards_invented_figures(gateway):
    gateway.text = "There were 9 reports worth $99."
    r = llm.narrate("3 reports, total $2645.00.")
    assert not r["verified"] and r["text"].startswith("3 reports")


def test_narration_survives_dead_gateway(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    r = llm.narrate("3 reports.")
    assert r["tier"] == "offline" and "unreachable" in r["label"]
