from datetime import date

from fastapi.testclient import TestClient

from release_gate import assistant, controls, gate, render, replay
from release_gate.app import app
from release_gate.spec import DRAFT, TEMPLATE, digest

TODAY = date(2030, 1, 1)


def evidence(spec):
    return {"replay": digest(spec), "assistant": digest(spec)}


def test_draft_has_every_finding_with_a_deadline_and_the_template_none():
    found = controls.findings(DRAFT, TODAY)
    assert [f["id"] for f in found] == [c[0] for c in controls.CONTROLS]
    assert found[0]["due"] == "2030-01-06"
    assert found[2]["due"] == "2030-01-16"
    assert controls.findings(TEMPLATE, TODAY) == []


def test_each_fix_closes_its_own_finding():
    for f in controls.findings(DRAFT, TODAY):
        fixed = DRAFT.model_copy(update=f["fix"])
        assert f["id"] not in {x["id"] for x in controls.findings(fixed, TODAY)}


def test_generated_files_follow_the_request():
    draft, good = render.files(DRAFT), render.files(TEMPLATE)
    assert '"kinesis:*"' in draft["main.tf"] and "kms_key_id" not in draft["main.tf"]
    assert '"kinesis:*"' not in good["main.tf"] and "aws_bedrock_guardrail" in good["main.tf"]
    assert "policy_id" in good["databricks.yml"] and "policy_id" not in draft["databricks.yml"]
    assert "SET MASK" in good["unity_catalog.sql"]


def test_replay_never_loses_data_but_append_duplicates_it():
    bad, good = replay.drill(DRAFT), replay.drill(TEMPLATE)
    assert bad["missing"] == good["missing"] == 0
    assert bad["duplicates"] == bad["reread"] == 1137 and not bad["passed"]
    assert good["duplicates"] == 0 and good["passed"]
    assert good["analyst_view"][0]["operator_name"] == "masked"


def test_slow_recovery_fails_even_without_duplicates():
    out = replay.drill(TEMPLATE.model_copy(update={"checkpoint_every": 2000}))
    assert out["duplicates"] == 0 and out["recovery_seconds"] > out["sla_seconds"]
    assert not out["passed"]


def test_assistant_launch_tests_catch_a_missing_guardrail_and_open_knowledge_base():
    assert assistant.regression(TEMPLATE)["passed"]
    failed = [c["name"] for c in assistant.regression(DRAFT)["cases"] if not c["passed"]]
    assert failed == ["Restricted records stay out", "Personal data is blocked"]


def test_template_reaches_prod_only_with_evidence_for_this_version():
    assert not gate.promote(TEMPLATE, "dev", evidence(DRAFT), TODAY)["promoted"]
    assert gate.promote(TEMPLATE, "dev", evidence(TEMPLATE), TODAY)["environment"] == "staging"
    assert gate.promote(TEMPLATE, "staging", evidence(TEMPLATE), TODAY)["environment"] == "prod"


def test_medium_finding_passes_staging_and_blocks_prod():
    spec = TEMPLATE.model_copy(update={"private_endpoints": False})
    assert gate.promote(spec, "dev", evidence(spec), TODAY)["promoted"]
    held = gate.promote(spec, "staging", evidence(spec), TODAY)
    assert held["environment"] == "staging" and held["blockers"][0].startswith("SEC-03")


def test_api_rejects_text_that_could_break_the_generated_files():
    client = TestClient(app)
    assert client.get("/health").status_code == 200
    assert client.post("/api/review", json={"team": "x`; DROP"}).status_code == 422
    assert "main.tf" in client.post("/api/review", json={}).json()["files"]
