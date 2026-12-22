from fastapi.testclient import TestClient

from call_inventory import catalog, gateway, scanner
from call_inventory.app import app, reset_state

client = TestClient(app)


def setup_function():
    reset_state()


def by_file():
    return {c["file"]: c for c in client.get("/api/inventory").json()["calls"]}


def test_inventory_finds_provider_model_features_and_data():
    calls = by_file()
    assert len(calls) == 5
    safety = calls["session_safety_review.py"]
    assert (safety["provider"], safety["model"], safety["data_class"]) == ("anthropic", "claude-sonnet-4-5", "PHI")
    assert safety["features"] == ["tool use"]
    assert calls["red_team_generator.py"]["provider"] == "together"
    assert calls["visit_summary.py"]["model"] == "gpt-4o"
    assert calls["eval_judge.py"]["provider"] == "bedrock"


def test_only_pinned_listed_gateway_calls_are_approved():
    calls = by_file()
    assert calls["annotation_assist.py"]["status"] == "approved"
    assert any("moving alias" in p for p in calls["session_safety_review.py"]["problems"])
    assert any("bypasses the gateway" in p for p in calls["eval_judge.py"]["problems"])


def test_add_needs_a_pinned_version_and_a_decision_record():
    body = {"provider": "openai", "model": "gpt-4o", "retention_days": 0, "baa": True, "decision": "no"}
    refused = client.post("/api/approved", json=body)
    assert refused.status_code == 422 and "pinned" in refused.json()["detail"] and "decision record" in refused.json()["detail"]
    body.update(model="gpt-4o-2024-08-06", decision="Security approved these sample terms.")
    assert client.post("/api/approved", json=body).status_code == 200
    assert "gpt-4o-2024-08-06" in client.get("/api/approved.md").text


def test_gateway_refuses_phi_without_a_baa_and_redacts_when_allowed():
    base = {"service": "s", "provider": "anthropic", "data_class": "PHI", "text": "MRN 00482913 call 206-555-0142"}
    refused = client.post("/api/gateway", json={**base, "model": "claude-haiku-4-5-20251001"}).json()
    assert refused["decision"] == "refused" and refused["would_send"] is None
    allowed = client.post("/api/gateway", json={**base, "model": "claude-sonnet-4-5-20250929"}).json()
    assert allowed["identifiers_removed"] == 2 and "00482913" not in allowed["would_send"]
    assert client.get("/api/log").json()["chain_intact"] is True


def test_editing_the_log_breaks_the_chain():
    log = []
    for _ in range(3):
        gateway.call(log, catalog.seed(), "s", "anthropic", "x-20250101", "unclassified", [], "t")
    log[1]["decision"] = "allowed"
    assert gateway.verify(log) is False


def test_run_time_model_is_refused_and_bad_python_is_rejected():
    code = "def f(patient_note, m):\n    return client.responses.create(model=m, input=patient_note)\n"
    [site] = scanner.scan_source(code, "p.py")
    assert site.model == "unknown" and site.data_class == "PHI"
    assert client.post("/api/scan", json={"code": "def ("}).status_code == 422
