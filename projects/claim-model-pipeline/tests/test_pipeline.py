import json

import pytest
from fastapi.testclient import TestClient

from claimpipe import agent, cli, extract, llm
from claimpipe.api import app
from claimpipe.pipeline import Ledger, eval_gate, run, scan_plan

client = TestClient(app)


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


@pytest.mark.parametrize("rid,status,stage", [("good", "awaiting-approval", None), ("opioid-regression", "blocked", "eval"),
                                             ("iam-wildcard", "blocked", "iam-scan"), ("slow-canary", "rolled-back", "canary")])
def test_each_release(rid, status, stage):
    res = run(rid)
    assert (res["status"], res["failed_stage"]) == (status, stage)


def test_regression_hides_in_one_field():
    gate = eval_gate("v3", "v2")
    assert not gate["passed"] and all(f.startswith("opioid") for f in gate["findings"])
    assert gate["table"]["candidate"]["body_part"] == gate["table"]["baseline"]["body_part"]


def test_scan_reads_string_policies():
    policy = json.dumps({"Statement": [{"Effect": "Allow", "Action": "s3:*", "Resource": ["*"]}]})
    assert len(scan_plan({"resource_changes": [{"address": "a", "change": {"after": {"policy": policy}}}]})) == 2


def test_two_person_rule_and_chain():
    led = Ledger()
    assert not led.approve(run("good"), "Dana")[0]
    assert not led.approve(run("iam-wildcard"), "lee")[0]
    assert led.approve(run("good"), "lee")[0] and led.verify()
    led.entries[0]["event"]["accepted"] = True
    assert not led.verify()


def test_cli_exit_codes(tmp_path):
    assert cli.main(["eval"]) == 0
    assert cli.main(["eval", "--release", "opioid-regression"]) == 1
    plan = tmp_path / "plan.json"
    plan.write_text(json.dumps({"resource_changes": []}))
    assert cli.main(["scan", "--plan", str(plan)]) == 0


def test_mcp():
    tools = client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"}).json()["result"]["tools"]
    assert tools and not any(w in t["name"] for t in tools for w in ("approve", "deploy"))
    out = client.post("/mcp", json={"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "get_iam_scan", "arguments": {"release": "iam-wildcard"}}}).json()
    assert "wildcard" in out["result"]["content"][0]["text"]
    assert client.post("/mcp", json={"jsonrpc": "2.0", "method": "notifications/initialized"}).status_code == 202


def test_agent_offline_is_labelled():
    out = agent.investigate("opioid-regression")
    assert {t["chosen_by"] for t in out["trace"]} == {"rule"} and "offline" in out["summary_source"]


def test_agent_rejects_invented_numbers(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda s, *a: ("get_canary", "m") if s == agent.PICK else ("Latency hit 99999 ms.", "m"))
    out = agent.investigate("slow-canary")
    assert out["trace"][0]["chosen_by"] == "model" and "rejected" in out["summary_source"]


def test_model_reply_validated(monkeypatch):
    assert extract.parse('{"body_part":"toe","opioid":true,"surgery":false,"attorney":false}') is None
    monkeypatch.setattr(llm, "chat", lambda *a: ('{"body_part":"back","opioid":false,"surgery":false,"attorney":false}', "m"))
    out = extract.read_note("Claimant reports lumbar pain. Tramadol prescribed.")
    assert out["disagree"] == ["opioid"] and out["needs_review"]


def test_page_and_health():
    assert client.get("/health").status_code == 200 and "pipeline" in client.get("/").text
    assert client.post("/api/releases/nope/run", json={}).status_code == 404


def test_agent_stops_calling_a_dead_gateway(monkeypatch):
    calls = []
    monkeypatch.setattr(llm, "chat", lambda *a: calls.append(a) or ("", "gateway unreachable: rules used"))
    agent.investigate("opioid-regression")
    assert len(calls) == 1
