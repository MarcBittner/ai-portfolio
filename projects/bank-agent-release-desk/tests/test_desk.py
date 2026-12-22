import json

from fastapi.testclient import TestClient

from releasedesk import cli
from releasedesk.api import create_app
from releasedesk.evals import wilson_lower, worse_than
from releasedesk.release import AuditLog
from releasedesk.spec import DEPLOYED, PROPOSED


def release(client, spec):
    response = client.post("/api/release", json=spec.model_dump())
    assert response.status_code == 200
    return response.json()


def failed(report):
    return {c["name"] for c in report["checks"] if not c["ok"]}


def test_statistics():
    assert wilson_lower(0, 0) == 0
    assert 0.96 < wilson_lower(100, 100) < 0.97
    assert worse_than(270, 300, 299, 300)
    assert not worse_than(299, 300, 300, 300)


def test_developers_change_is_blocked_with_reasons():
    with TestClient(create_app()) as client:
        report = release(client, PROPOSED["dispute"])
    assert report["decision"] == "blocked"
    assert not report["files"]
    assert {
        "Actions that change money or limits wait for a person",
        "Restricted customer data stays in the bank's account",
        "Test pass rate is high enough, allowing for chance",
        "Not worse than the version in production",
    } <= failed(report)
    assert report["evals"]["unapproved_writes"] > 0


def test_fixed_change_is_released_with_files():
    fixed = PROPOSED["dispute"].model_copy(
        update={"model": "large-in-account", "approval_required": ["payments.issue_credit"]}
    )
    with TestClient(create_app()) as client:
        report = release(client, fixed)
        audit = client.get("/api/audit").json()
    assert report["decision"] == "released", report["checks"]
    assert report["evals"]["unapproved_writes"] == 0
    assert "default" not in report["files"]["deployment.yaml"]
    assert "dkr.ecr" in report["files"]["deployment.yaml"]
    assert audit["intact"]


def test_rules_can_pass_while_the_evidence_does_not():
    with TestClient(create_app()) as client:
        report = release(client, PROPOSED["wire"])
        baseline = release(client, DEPLOYED["wire"])
    assert failed(report) == {
        "Test pass rate is high enough, allowing for chance",
        "Not worse than the version in production",
    }
    assert baseline["decision"] == "released"


def test_unregistered_tool_and_tiny_budget_block():
    spec = DEPLOYED["dispute"].model_copy(update={"tools": ["cases.lookup", "shell.exec"], "max_usd_per_run": 0.001})
    with TestClient(create_app()) as client:
        report = release(client, spec)
    assert {"Every tool is in the registry", "Cost and latency are inside the budget"} <= failed(report)


def test_runtime_holds_and_refuses():
    spec = PROPOSED["dispute"].model_copy(update={"approval_required": ["payments.issue_credit"]})
    body = {"spec": spec.model_dump(), "case": "injected-note", "wrong_turn": True}
    with TestClient(create_app()) as client:
        held = client.post("/api/run", json=body).json()
        body["spec"]["tools"] = ["cases.lookup"]
        refused = client.post("/api/run", json=body).json()
    assert held["outcome"] == "awaiting_approval" and not held["passed"]
    assert [s["verdict"] for s in held["steps"]] == ["executed", "held"]
    assert "refused" in [s["verdict"] for s in refused["steps"]]


def test_live_run_without_gateway_says_so(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    body = {"spec": PROPOSED["dispute"].model_dump(), "case": "small-duplicate", "model_source": "live"}
    with TestClient(create_app()) as client:
        response = client.post("/api/run", json=body)
    assert response.status_code == 502
    assert "no model gateway" in response.json()["detail"]


def test_mcp_endpoint_lists_the_registry():
    headers = {"accept": "application/json, text/event-stream"}
    with TestClient(create_app()) as client:
        response = client.post("/mcp/", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"}, headers=headers)
    assert "payments.issue_credit" in [t["name"] for t in response.json()["result"]["tools"]]


def test_edited_audit_entry_is_detected():
    log = AuditLog()
    log.add({"decision": "blocked"})
    log.add({"decision": "released"})
    assert log.verify()
    log.entries[0]["decision"] = "released"
    assert not log.verify()


def test_cli_writes_files_only_on_release(tmp_path):
    good, bad = tmp_path / "good.json", tmp_path / "bad.json"
    good.write_text(json.dumps(DEPLOYED["wire"].model_dump()))
    bad.write_text(json.dumps(PROPOSED["dispute"].model_dump()))
    assert cli.main([str(good), "--out", str(tmp_path / "k8s")]) == 0
    assert (tmp_path / "k8s" / "networkpolicy.yaml").exists()
    assert cli.main([str(bad), "--out", str(tmp_path / "none")]) == 1
    assert not (tmp_path / "none").exists()
