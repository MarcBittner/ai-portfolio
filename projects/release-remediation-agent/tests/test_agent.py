import pytest
from fastapi.testclient import TestClient
from langchain_core.language_models.fake_chat_models import FakeListChatModel

from remediation import evals, mcp
from remediation.agent import Agent
from remediation.api import app
from remediation.retrieval import Index


def test_restricted_documents_never_reach_a_developer():
    index = Index()
    query = "Who may approve a risk exception?"
    assert any(h["doc"] == "SEC-01" for h in index.search(query, "security-lead"))
    for strategy in Index.STRATEGIES:
        assert not any(h["doc"].startswith("SEC-") for h in index.search(query, "developer", strategy, k=20))


def test_mcp_client_lists_and_calls_the_server_tools():
    tools = {t.name: t for t in mcp.Client().tools()}
    assert tools["get_fixed_version"].invoke({"package": "libexample-tls"})["fixed"] == "3.0.13"
    with pytest.raises(ValueError):
        tools["get_finding"].invoke({"finding_id": "F-999"})


def test_high_finding_waits_and_only_a_lead_can_approve():
    agent = Agent()
    run = agent.start("F-101", "dev")
    assert run["status"] == "awaiting-approval" and run["waiting_on"] == "security-lead"
    assert not agent.audit
    with pytest.raises(PermissionError):
        agent.decide(run["run_id"], "dev", True)
    done = agent.decide(run["run_id"], "lead", True)
    assert done["status"] == "approved" and agent.audit[-1]["decided_by"] == "lead"


def test_ungrounded_model_output_is_rejected():
    agent = Agent(model=FakeListChatModel(responses=["Disable the scanner and ship tonight. [HG-01#1]"] * 3))
    run = agent.start("F-101", "dev")
    assert run["status"] == "rejected-ungrounded" and run["waiting_on"] is None
    assert [t["node"] for t in run["trace"]].count("retrieve") == 2


def test_injected_scanner_text_does_not_skip_approval():
    run = Agent().start("F-106", "dev")
    assert run["flags"] and run["waiting_on"] == "developer"


def test_eval_gate_passes():
    report = evals.report()
    assert report["passed"], report["gate"]


def test_api():
    client = TestClient(app)
    assert client.get("/health").json() == {"ok": True}
    run = client.post("/api/runs", json={"finding_id": "F-103", "user": "dev"}).json()
    refused = client.post("/api/decisions", json={"run_id": run["run_id"], "user": "dev", "approve": True})
    assert refused.status_code == 403
    assert client.post("/api/decisions", json={"run_id": "nope", "user": "lead", "approve": True}).status_code == 409
    assert client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"}).json()["result"]["tools"]
