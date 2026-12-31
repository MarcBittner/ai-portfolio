from fastapi.testclient import TestClient

from mergedesk import engine
from mergedesk.app import app

client = TestClient(app)


def state(plan, test):
    return next(t["state"] for t in plan["tests"] if t["test"] == test)


def test_a_bug_in_a_library_blocks_the_merge_through_a_dependent_service():
    p = engine.plan(["lib/money/rounding.py"])
    assert p["verdict"] == "BLOCKED"
    assert state(p, "billing_invoice_it") == "failed"
    assert state(p, "console_unit") == "skipped"


def test_full_run_reuses_only_unchanged_inputs():
    p = engine.plan(["lib/money/rounding.py"], select=False)
    assert state(p, "console_unit") == "cached"
    assert state(p, "money_unit") == "passed"


def test_flaky_test_does_not_block():
    p = engine.plan(["lib/queue/backoff.py"])
    assert state(p, "worker_retry_it") == "quarantined"
    assert p["verdict"] == "MAY MERGE"


def test_pipeline_edit_trusts_no_cache():
    assert engine.plan(["ci/pipeline.yml"])["counts"] == {"run": len(engine.TESTS), "cached": 0, "skipped": 0}


def test_agent_on_production_waits_for_a_person():
    p = client.post("/api/plan", json={"files": ["deploy/prod.tf"], "author": "agent", "asks": ["secret"]}).json()
    assert p["verdict"] == "WAITS FOR A PERSON"
    assert p["access"][0]["allowed"] is False
    assert engine.plan(["deploy/prod.tf"])["verdict"] == "MAY MERGE"


def test_unknown_file_is_refused():
    assert client.post("/api/plan", json={"files": ["nope.py"]}).status_code == 422
    assert client.get("/").status_code == 200
