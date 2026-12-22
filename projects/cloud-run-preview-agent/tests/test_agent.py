import json

import pytest
from fastapi.testclient import TestClient

from previewagent import agent, catalog, comment, gate
from previewagent.app import app

client = TestClient(app)


def ask(number, **changes):
    return {"number": number, **catalog.PULL_REQUESTS[number]["asks"], **changes}


def test_every_request_has_a_plan_that_matches_it():
    for number, settings in catalog.every_request():
        found = {f["rule"] for f in gate.findings(agent.load_plan(number, settings))}
        expected = {rule for rule, hit in (
            ("public-invoker", settings["public_access"]), ("no-expiry", settings["ttl_hours"] == 0),
            ("too-many-instances", settings["max_instances"] == 20),
            ("production-data", settings["data_mode"] == "production_copy")) if hit}
        assert found == expected, (number, settings)


def test_preview_holds_the_changed_service_and_its_dependency_only():
    assert catalog.services_for(103) == ["dispute-api", "payer-letter-worker"]
    assert catalog.services_for(101) == ["claims-intake"]


def test_agent_fixes_public_access_itself_then_the_holiday_bug_blocks_promotion():
    result = client.post("/api/run", json=ask(102)).json()
    assert result["settings"]["public_access"] is False
    assert len(result["attempts"]) == 2
    assert result["verdict"] == "checks_failed"
    assert [c["passed"] for c in result["checks"]] == [True, False]
    assert client.post("/api/promote", json=ask(102)).status_code == 409


def test_fix_commit_passes_and_can_be_promoted():
    assert client.post("/api/run", json=ask(102, fixed=True)).json()["verdict"] == "ready"
    shares = client.post("/api/promote", json=ask(102, fixed=True)).json()
    assert [s["revision_traffic"] for s in shares] == [10, 50, 100]


def test_patient_data_waits_for_a_person_and_nothing_is_deployed():
    result = client.post("/api/run", json=ask(103)).json()
    assert result["verdict"] == "needs_person"
    assert result["checks"] == []
    assert not any("deploy (simulated)" in s["title"] for s in result["steps"])
    assert client.post("/api/run", json=ask(103, data_mode="synthetic")).json()["verdict"] == "ready"


def test_model_comment_that_drops_a_finding_is_replaced():
    result = agent.run(102, catalog.PULL_REQUESTS[102]["asks"])
    bad = comment.write(result, chat=lambda prompt, visitor: ("All good.", "model"))
    assert bad["source"] == "Fixed template" and "public-invoker" in bad["text"]
    good = comment.write(result, chat=lambda prompt, visitor: (prompt, "model"))
    assert good["source"] == "model"


@pytest.mark.parametrize("path", ["/", "/health", "/api/pulls"])
def test_pages_answer(path):
    assert client.get(path).status_code == 200


def test_gate_command_fails_a_plan_with_findings(tmp_path):
    for settings, code in ((catalog.PULL_REQUESTS[103]["asks"], 1), (catalog.PULL_REQUESTS[101]["asks"], 0)):
        number = 103 if code else 101
        path = tmp_path / f"{number}.json"
        path.write_text(json.dumps(agent.load_plan(number, settings)))
        assert gate.main([str(path)]) == code
