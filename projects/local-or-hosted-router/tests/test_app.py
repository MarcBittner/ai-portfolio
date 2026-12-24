import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient

from routedesk import gate, gateway, router
from routedesk.api import create_app
from routedesk.checks import passed

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture()
def client():
    with TestClient(create_app()) as c:
        yield c


def rpc(client, method, params, token="demo-purchasing"):
    headers = {"accept": "application/json, text/event-stream"}
    if token:
        headers["authorization"] = f"Bearer {token}"
    r = client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params}, headers=headers)
    assert r.status_code == 200, r.text
    return r.json()["result"]


def test_checkers():
    assert passed({"type": "number", "value": 816}, "The total is 816.")
    assert not passed({"type": "label", "ok": ["auth"]}, "data")
    assert passed({"type": "json", "value": {"a": 1}}, '```json\n{"a": 1}\n```')
    assert passed({"type": "sql", "answer": "select count(*) from orders"}, "SELECT COUNT(id) FROM orders;")
    assert not passed({"type": "sql", "answer": "select count(*) from orders"}, "DROP TABLE orders")
    assert not passed({"type": "regex", "yes": ["ab"], "no": []}, "(")


def test_both_models_answered_every_task():
    ids = {t["id"] for t in router.tasks()}
    assert len(ids) == 48
    for model in ("local", "hosted"):
        assert set(router.results(model)["answers"]) == ids


def test_score_uses_dev_half_only():
    for kind in {t["kind"] for t in router.tasks()}:
        dev = [t for t in router.tasks() if t["kind"] == kind and t["split"] == "dev"]
        assert router.kind_fail_rate(kind) == sum(not router.outcomes()[t["id"]]["local"] for t in dev) / len(dev)


def test_router_beats_local_and_saves_hosted_calls():
    r = router.evaluate()
    assert r["routed_pass"] > r["all_local_pass"]
    assert r["sent_to_hosted"] < r["tasks"]
    assert router.evaluate(101)["routed_pass"] == r["all_local_pass"]
    assert router.evaluate(0)["routed_pass"] == r["all_hosted_pass"]


def test_gate_passes_and_fails():
    assert gate.main([]) == 0
    assert gate.main(["--threshold", "101"]) == 1


def test_composite_action_command_runs():
    action = yaml.safe_load((ROOT / "actions/route-eval-gate/action.yml").read_text())
    assert action["runs"]["using"] == "composite"
    env = {**os.environ, "PYTHONPATH": str(ROOT / "src")}
    cmd = [sys.executable, "-m", "routedesk.gate", "--threshold", action["inputs"]["threshold"]["default"],
           "--min-pass", action["inputs"]["min-pass"]["default"], "--max-hosted", action["inputs"]["max-hosted"]["default"]]
    assert subprocess.run(cmd, env=env, capture_output=True).returncode == 0


def test_mcp_needs_a_token(client):
    assert rpc(client, "tools/list", {}, token=None)["tools"] == []
    assert rpc(client, "tools/call", {"name": "route_request", "arguments": {"prompt": "x", "kind": "sql"}}, token="wrong")["isError"]


def test_mcp_tools(client):
    assert {t["name"] for t in rpc(client, "tools/list", {})["tools"]} == {"route_request", "router_eval", "adoption_report"}
    out = rpc(client, "tools/call", {"name": "route_request", "arguments": {"prompt": "What does this print?", "kind": "java-read"}})
    assert out["structuredContent"]["route"] == "hosted" and out["structuredContent"]["team"] == "purchasing"
    teams = rpc(client, "tools/call", {"name": "adoption_report", "arguments": {}})["structuredContent"]["teams"]
    assert [t["team"] for t in teams] == ["purchasing"]
    assert rpc(client, "tools/call", {"name": "route_request", "arguments": {"prompt": "x", "kind": "sql", "team": "platform"}})["isError"]


def test_stdio_transport():
    messages = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "1"}}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "adoption_report", "arguments": {}}},
    ]
    env = {**os.environ, "PYTHONPATH": str(ROOT / "src"), "ROUTER_TOKEN": "demo-platform"}
    p = subprocess.Popen([sys.executable, "-m", "routedesk.server"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, env=env)
    try:
        for m in messages:
            p.stdin.write(json.dumps(m) + "\n")
        p.stdin.flush()
        p.stdout.readline()
        reply = json.loads(p.stdout.readline())
    finally:
        p.kill()
        p.wait()
    assert len(reply["result"]["structuredContent"]["teams"]) == 5


def test_web_api(client, monkeypatch):
    assert client.get("/health").json() == {"status": "ok"}
    assert "Which of your engineers" in client.get("/").text
    assert client.get("/api/setup").json()["samples"]
    assert client.get("/api/eval?threshold=25").json()["tasks"] == 24
    assert client.get("/api/eval?split=nope").status_code == 422
    assert client.get("/api/recorded/java-read-2").json()["hosted"]["passed"]
    assert client.get("/api/recorded/none").status_code == 404
    assert client.post("/api/tool", json={"name": "adoption_report"}).json()["isError"]
    client.post("/api/tool", json={"token": "demo-contracts", "name": "route_request", "arguments": {"prompt": "x", "kind": "sql"}})
    mine = {t["team"]: t["your_calls"] for t in client.get("/api/adoption").json()["teams"]}
    assert mine["contracts"] == 1
    monkeypatch.setattr(gateway, "ask", lambda *_: ("7", "test tier"))
    assert client.post("/api/run", json={"task_id": "java-read-2"}).json()["passed"]
    monkeypatch.setattr(gateway, "ask", lambda *_: None)
    assert client.post("/api/run", json={"prompt": "hi"}).status_code == 424
