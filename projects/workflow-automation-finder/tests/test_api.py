import pytest
from fastapi.testclient import TestClient

from waf.api import app, create_app
from waf.examples import EXAMPLES

client = TestClient(app)


def run(task):
    r = client.post("/run", json={"task": task})
    assert r.status_code == 200, r.text
    return r.json()


def test_health_and_tools():
    assert client.get("/health").json()["status"] == "ok"
    tools = client.get("/tools").json()
    assert tools["count"] == 7
    assert {t["name"] for t in tools["tools"]} == {
        "find_automation_candidates", "list_risks", "search_notes", "build_integration",
        "validate_integration", "diagnose_failure", "measure_payoff"}


def test_customers():
    body = client.get("/customers").json()
    assert set(body["customers"]) == {"northbound", "larkspur", "ridgeback"}


@pytest.mark.parametrize("example", EXAMPLES, ids=lambda e: e["id"])
def test_full_engagement(example):
    body = run(example["task"])
    assert all(s["ok"] for s in body["steps"])
    assert [s["tool"] for s in body["steps"]][:4] == [
        "find_automation_candidates", "list_risks", "build_integration",
        "validate_integration"]
    assert body["narration"]["source"] == "template"
    assert body["view"]["payoff"]["verdict"]


def test_clean_customer_is_ready_only_after_validation():
    view = run("Generate the integration for larkspur and validate it.")["view"]
    assert view["validation"]["passed"] and view["artifact"]["status"] == "ready"


def test_artifact_never_ready_without_a_validator_pass():
    view = run("Build the integration for larkspur.")["view"]
    assert view["artifact"]["status"] == "draft"
    assert "validation" not in view


def test_broken_customer_is_diagnosed_then_patched():
    body = run("Diagnose why the integration fails for ridgeback.")
    assert [s["tool"] for s in body["steps"]] == [
        "build_integration", "validate_integration", "diagnose_failure"]
    view = body["view"]
    assert not view["validation"]["passed"]
    assert view["diagnosis"]["cause"] == "field_renamed" and view["diagnosis"]["fixed"]
    assert view["artifact"]["status"] == "ready"


def test_unfixed_failure_is_blocked():
    body = run("Generate the integration for ridgeback and validate it.")
    assert body["view"]["artifact"]["status"] == "blocked"


def test_payoff_task():
    view = run("Measure the payoff for ridgeback.")["view"]
    assert view["payoff"]["verdict"] == "partly paid off"


def test_unknown_customer_is_a_plain_answer():
    body = run("Analyze customer nobody.")
    assert body["steps"] == [] and "northbound" in body["answer"]


def test_secrets_are_masked_in_task():
    assert "whsec_" not in run("Analyze northbound whsec_demo_northbound")["task"]


def test_run_rejects_bad_requests():
    assert client.post("/run", json={"task": ""}).status_code == 422
    assert client.post("/run", json={"task": "x" * 8001}).status_code == 422


def test_eval_endpoint_matches_gate():
    assert client.get("/eval").json()["passed"] is True


def test_index_has_the_guided_path():
    html = client.get("/").text
    for needle in ("Analyze", "Generate", "Diagnose failures", "Measure payoff", "Eval"):
        assert needle in html


def test_run_over_stdio_transport(monkeypatch):
    monkeypatch.setenv("WAF_TRANSPORT", "stdio")
    body = run("Measure the payoff for northbound.")
    assert body["transport"] == "stdio" and body["view"]["payoff"]["verdict"] == "paid off"


def test_mcp_path_is_mounted():
    headers = {"accept": "application/json, text/event-stream"}
    with TestClient(create_app()) as fresh:
        assert fresh.post("/mcp", json={}, headers=headers).status_code != 404


def test_narrate_endpoint_uses_stored_facts_only(monkeypatch):
    body = run("Measure the payoff for northbound.")
    assert body["facts_id"]
    seen = {}

    def fake(text, visitor=""):
        seen["text"] = text
        return {"text": "ok", "source": "gateway:free", "label": "free model"}

    monkeypatch.setattr("waf.api.narrate", fake)
    r = client.post(f"/narrate/{body['facts_id']}")
    assert r.status_code == 200 and seen["text"] == body["view"]["facts"]
    assert client.post("/narrate/nope").status_code == 404
