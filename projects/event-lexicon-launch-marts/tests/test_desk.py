import json
import os
import re
import subprocess
import sys
from pathlib import Path

import duckdb
import pytest
from fastapi.testclient import TestClient

from launchdesk import project, rules, sample
from launchdesk.api import app

client = TestClient(app)


def test_release_1_is_held_and_release_2_reports():
    bad = client.get("/api/release/1").json()
    assert bad["report"] is None and bad["signup_events"] < bad["seats"]
    problems = {f["problem"] for f in bad["findings"]}
    assert {"Name not in the lexicon", "Sent twice (retry)", "Required property session_id missing"} <= problems
    assert any(p.startswith("Banned property support_reason") for p in problems)
    good = client.get("/api/release/2").json()
    assert good["failed"] == 0 and good["findings"] == [] and good["signup_events"] == good["seats"]
    small = [r for r in good["report"] if r["employer"] == "Tern & Co"]
    assert small[0]["signed_up"] is None


def test_requirement_is_checked_then_added():
    bad = client.post("/api/lexicon", json={"event_name": "Session Rating", "properties": "email"})
    assert bad.status_code == 422 and len(bad.json()["detail"]) == 4
    ok = client.post("/api/lexicon", json={"event_name": "group_session_rated", "properties": "session_id, platform"})
    assert ok.status_code == 200 and ok.json()[-1]["event_name"] == "group_session_rated"
    assert len(client.post("/api/reset", json={}).json()) == 3


def test_every_model_but_legacy_meets_conventions():
    for m in rules.model_review():
        assert m["layer"] == "legacy" or m["failed"] == [], m


def test_draft_review_and_context():
    notes = client.post("/api/review", json={"sql": "select * from analytics.legacy_signups"}).json()["notes"]
    assert len(notes) == 3
    assert "mart_group_launch_by_employer" in client.get("/api/context").text


def test_looker_fields_exist_in_the_mart():
    view = (project.ROOT / "looker" / "group_launch.view.lkml").read_text()
    columns = {c["name"] for c in project.docs()["mart_group_launch_by_employer"]["columns"]}
    assert set(re.findall(r"\$\{TABLE\}\.(\w+)", view)) == columns


@pytest.mark.parametrize("release", [1, 2])
def test_real_dbt_agrees_with_the_app(release, tmp_path):
    db = tmp_path / "launch.duckdb"
    con = duckdb.connect(str(db))
    for name, rows in sample.tables(release).items():
        project.load(con, name, rows)
    con.close()
    dbt = Path(sys.executable).parent / "dbt"
    args = ["--project-dir", str(project.DBT), "--profiles-dir", str(project.DBT),
            "--target-path", str(tmp_path / "target"), "--log-path", str(tmp_path / "logs")]
    env = {**os.environ, "LAUNCH_DB": str(db), "DBT_SEND_ANONYMOUS_USAGE_STATS": "false"}
    for cmd in (["seed"], ["run"], ["test"]):
        done = subprocess.run([str(dbt), *cmd, *args], check=False, env=env, capture_output=True, text=True)
        assert cmd == ["test"] or done.returncode == 0, done.stdout
    results = json.loads((tmp_path / "target" / "run_results.json").read_text())["results"]
    mine = project.run_tests(project.build(release, project.lexicon_seed()))
    assert len(results) == len(mine)
    assert sorted(r["failures"] for r in results) == sorted(t["failing_rows"] for t in mine)
