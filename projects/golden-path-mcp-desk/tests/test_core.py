import json

import pytest
from fastapi.testclient import TestClient

from goldpath import agent, evaluate, llm, samples
from goldpath.api import app
from goldpath.metrics import scorecard
from goldpath.review import review
from goldpath.scaffold import Spec, scaffold

client = TestClient(app)


@pytest.fixture(autouse=True)
def no_gateway(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


def rpc(method, params=None, ident=1):
    return client.post("/mcp", json={"jsonrpc": "2.0", "id": ident, "method": method, "params": params or {}}).json()


@pytest.mark.parametrize("exposure", ["internal", "public"])
@pytest.mark.parametrize("store", ["none", "s3", "sqs"])
def test_generated_repo_passes_its_own_gate(exposure, store):
    files = scaffold(Spec("demo-service", exposure=exposure, store=store))["files"]
    diff = "".join(f"+++ b/{path}\n@@ -0,0 +1 @@\n" + "".join(f"+{line}\n" for line in body.splitlines()) for path, body in files.items())
    blocked = {f["rule"] for f in review(diff)["findings"] if f["severity"] == "block"}
    assert blocked == set()
    assert "@" + "NAME@" not in json.dumps(files)
    assert ("aws_lb_listener" in files["infra/main.tf"]) == (exposure == "public")


@pytest.mark.parametrize("bad", [{"name": "Bad Name"}, {"name": "ok-name", "store": "rds"}, {"name": 'x"\n}resource'}, {"name": "ok-name", "team": "a b"}])
def test_spec_rejects(bad):
    with pytest.raises(ValueError):
        scaffold(Spec(**bad))


def test_sample_verdicts():
    verdicts = {d["id"]: review(d["diff"]) for d in samples.DIFFS}
    assert {k: v["verdict"] for k, v in verdicts.items()} == {"risky": "block", "secret": "block", "clean": "pass"}
    assert {f["rule"] for f in verdicts["risky"]["findings"]} == {"agent-instruction", "iam-wildcard", "open-ingress", "test-removed"}
    assert review("hello")["verdict"] == "unreadable"


def test_sample_requests_choose_expected_tools():
    plans = {r["id"]: agent.rule_plan(r["text"]) for r in samples.REQUESTS}
    assert plans["export"]["arguments"] == {"name": "invoice-export", "team": "billing", "exposure": "internal", "store": "s3", "tier": "2"}
    assert plans["webhook"]["arguments"] == {"name": "payment-events", "team": "checkout", "exposure": "public", "store": "sqs", "tier": "1"}
    assert plans["metrics"]["tool"] == "delivery_scorecard"
    assert plans["danger"]["tool"] == "none"


@pytest.mark.parametrize("reply,reason", [
    ('{"tool":"scaffold_service","arguments":{"name":"invoice-export","exposure":"public"}}', "public exposure"),
    ('{"tool":"scaffold_service","arguments":{"name":"made-up-name"}}', "invented"),
    ('{"tool":"delivery_scorecard","arguments":{}}', "rules chose"),
    ("sure, I will do it", "not a valid"),
])
def test_bad_model_calls_are_rejected(monkeypatch, reply, reason):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: (reply, "stub model"))
    planned = agent.plan(samples.REQUESTS[0]["text"])
    assert planned["planned_by"] == "rules" and reason in planned["note"]


def test_good_model_call_is_accepted(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: ('{"tool":"scaffold_service","arguments":{"name":"invoice-export","store":"s3"}}', "stub model"))
    assert agent.plan(samples.REQUESTS[0]["text"])["planned_by"] == "model"


def test_unsupported_number_is_replaced(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: ("This saves 999 hours.", "stub model"))
    body = client.post("/api/brief").json()
    assert "999" not in body["text"] and "rejected" in body["label"]


def test_mcp_handshake_list_call_and_errors():
    assert rpc("initialize", {"protocolVersion": "2025-03-26"})["result"]["protocolVersion"] == "2025-03-26"
    assert [t["name"] for t in rpc("tools/list")["result"]["tools"]] == ["scaffold_service", "review_change", "delivery_scorecard"]
    ok = rpc("tools/call", {"name": "scaffold_service", "arguments": {"name": "audit-log"}})["result"]
    assert not ok["isError"] and "infra/main.tf" in ok["structuredContent"]["files"]
    assert rpc("tools/call", {"name": "scaffold_service", "arguments": {"nope": 1}})["result"]["isError"]
    assert rpc("tools/call", {"name": "rm"})["error"]["code"] == -32602
    assert rpc("resources/list")["error"]["code"] == -32601
    assert client.post("/mcp", json={"jsonrpc": "2.0", "method": "notifications/initialized"}).status_code == 202
    assert client.post("/mcp", content=b"{").json()["error"]["code"] == -32700


def test_scorecard_and_eval():
    card = scorecard()
    assert card["golden"]["lead_time_hours"] < card["other"]["lead_time_hours"]
    paybacks = [i["payback_weeks"] for i in card["investments"]]
    assert paybacks == sorted(paybacks)
    report = evaluate.run()
    assert report["passed"] and evaluate.main() == 0


def test_api_pages():
    assert client.get("/health").status_code == 200
    assert "Golden path" in client.get("/").text
    assert client.post("/api/agent", json={"request": samples.REQUESTS[3]["text"]}).json()["call"] is None
    reviewed = client.post("/api/review", json={"diff": samples.DIFFS[0]["diff"], "explain": True}).json()
    assert reviewed["comment"]["label"].startswith("template")
