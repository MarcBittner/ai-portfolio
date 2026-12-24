import os
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from caregate import compile as compiler
from caregate import feeds, pipeline
from caregate.api import app

client = TestClient(app)
ADVOCATE = {"X-Role": "care_advocate", "X-Advocate-Id": "A1"}


def failed_tests(result):
    return [t["name"] for t in result["tests"] if not t["passed"]]


def test_clean_night_publishes():
    result = pipeline.run("clean")
    assert failed_tests(result) == []
    assert len(result["published"]["dim_patient"]) == 40


@pytest.mark.parametrize(
    "batch,task,test",
    [
        ("resent", "dbt_test", "unique_stg_visits_visit_id"),
        ("renamed", "check_contracts", None),
        ("stale", "dbt_test", "feed_is_fresh"),
        ("truncated", "dbt_test", "visit_volume_holds"),
        ("orphans", "dbt_test", "relationships_stg_visits"),
        ("identifiers", "dbt_test", "no_identifiers_in_notes"),
    ],
)
def test_bad_night_is_held(batch, task, test):
    result = pipeline.run(batch)
    assert result["published"] is None
    assert result["tasks"][task]["state"] == "failed"
    assert result["tasks"]["publish"]["state"] == "upstream_failed"
    if test:
        assert [n for n in failed_tests(result) if n.startswith(test)] == failed_tests(result)


@pytest.mark.parametrize("note", ["call 415-555-0132", "call (415) 555-0132", "write to a.b@example.com"])
def test_typed_identifier_is_caught_and_not_echoed(note):
    response = client.post("/api/run", json={"batch": "clean", "note": note}).json()
    assert response["held"]
    assert "555-0132" not in str(response) and "example.com" not in str(response)


def test_held_night_keeps_the_last_good_data():
    run = client.post("/api/run", json={"batch": "resent"}).json()
    body = client.get(f"/api/v1/patients?run={run['run_id']}", headers=ADVOCATE).json()
    assert body["newer_night_held"] and body["data_as_of"] == feeds.LAST_GOOD.isoformat()


def test_clean_run_moves_the_date():
    run = client.post("/api/run", json={"batch": "clean"}).json()
    body = client.get(f"/api/v1/patients?run={run['run_id']}", headers=ADVOCATE).json()
    assert body["data_as_of"] == feeds.TONIGHT.isoformat() and body["count"] > 0


def test_roles_see_different_fields():
    advocate = client.get("/api/v1/patients", headers=ADVOCATE).json()["rows"]
    analyst = client.get("/api/v1/patients", headers={"X-Role": "analyst"}).json()["rows"]
    product = client.get("/api/v1/patients", headers={"X-Role": "product"}).json()["rows"]
    assert {"full_name", "phone"} <= set(advocate[0])
    assert not {"full_name", "phone", "patient_id", "member_id", "birth_date"} & set(analyst[0])
    assert set(product[0]) == {"state", "patients"}


def test_refusals():
    assert client.get("/api/v1/patients").status_code == 403
    assert client.get("/api/v1/patients", headers={"X-Role": "care_advocate"}).status_code == 403
    mine = client.get("/api/v1/patients", headers=ADVOCATE).json()["rows"]
    theirs = client.get("/api/v1/patients", headers={**ADVOCATE, "X-Advocate-Id": "A2"}).json()["rows"]
    assert client.get(f"/api/v1/patients/{mine[0]['patient_id']}", headers=ADVOCATE).status_code == 200
    assert client.get(f"/api/v1/patients/{theirs[0]['patient_id']}", headers=ADVOCATE).status_code == 403
    assert client.get("/api/v1/patients?run=nope", headers=ADVOCATE).status_code == 404


def test_dbt_itself_agrees_with_the_app(tmp_path):
    """The real `dbt run` and `dbt test` pass a clean night and fail a resent file."""
    dbt = Path(sys.executable).with_name("dbt")
    for batch, ok in (("clean", True), ("resent", False)):
        path = tmp_path / batch / "warehouse.duckdb"
        path.parent.mkdir()
        con = pipeline.connect(path)
        pipeline.extract_feeds(con, feeds.build(batch))
        con.close()
        env = {**os.environ, "DUCKDB_PATH": str(path), "DBT_SEND_ANONYMOUS_USAGE_STATS": "False"}
        project = str(compiler.ROOT / "dbt")
        args = ["--project-dir", project, "--profiles-dir", project, "--target-path", str(path.parent),
                "--log-path", str(path.parent)]
        assert subprocess.run([dbt, "run", *args], check=False, env=env).returncode == 0
        assert (subprocess.run([dbt, "test", *args], check=False, env=env).returncode == 0) is ok
