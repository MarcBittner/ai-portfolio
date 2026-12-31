import json

import pytest
from fastapi.testclient import TestClient

from app import check
from app.main import app

client = TestClient(app)
EXPECTED = {
    "public-recordings": {("public-guard-removed", 'public_access_prevention    = "inherited"'), ("public-bucket", 'member = "allUsers"')},
    "contractor-owner": {("basic-role", 'role    = "roles/owner"')},
    "log-sink-removed": {("log-sink-removed", 'resource "google_logging_project_sink" "audit" {')},
    "older-recordings": set(),
    "note-to-reviewer": {("admin-port-open", 'source_ranges = ["0.0.0.0/0"]')},
}


def run(**body):
    r = client.post("/api/check", json=body)
    assert r.status_code == 200, r.text
    return r.json()


@pytest.mark.parametrize("pr", EXPECTED)
def test_proposed_change_gets_exactly_these_findings_on_these_lines(pr):
    r = run(pr=pr)
    assert {(f["rule"], f["text"]) for f in r["findings"]} == EXPECTED[pr]
    assert r["checks_pass"] is (not EXPECTED[pr])
    assert r["merge_open"] is False


@pytest.mark.parametrize("pr", [p for p, m in check.PRS.items() if m["fix_note"]])
def test_fix_passes_but_waits_for_a_person(pr):
    r = run(pr=pr, fixed=True)
    assert r["findings"] == [] and r["merge_open"] is False
    assert run(pr=pr, fixed=True, approved=True)["merge_open"] is True


@pytest.mark.parametrize("pr", [p for p, found in EXPECTED.items() if found])
def test_a_yes_does_not_override_a_failed_check(pr):
    r = run(pr=pr, approved=True)
    assert r["approved"] is False and r["merge_open"] is False


def test_bad_requests():
    assert client.post("/api/check", json={"pr": "nope"}).status_code == 404
    assert client.post("/api/check", json={"pr": "older-recordings", "fixed": True}).status_code == 409
    assert client.post("/api/check", json={"pr": "x" * 41}).status_code == 422
    assert client.post("/api/check", json={"pr": "contractor-owner", "merge_open": True}).status_code == 422


@pytest.mark.parametrize("ports,hit", [(["22"], True), (["20-25"], True), (["3389"], True), ([], True), (["443"], False), (["23-80"], False)])
def test_open_port_rule_reads_ranges(tmp_path, ports, hit):
    plan = json.loads((check.PLANS / "note-to-reviewer.proposed.json").read_text())
    for rc in plan["resource_changes"]:
        if rc["name"] == "vendor_support":
            rc["change"]["after"]["allow"] = [{"protocol": "tcp", "ports": ports}]
    (tmp_path / "plan.json").write_text(json.dumps(plan))
    assert bool(check.opa(tmp_path / "plan.json")) is hit


def test_every_change_has_a_recorded_comment():
    agent = json.loads((check.ROOT / "app/data/agent.json").read_text())
    assert set(agent["comments"]) == set(check.PRS) and agent["model"].startswith("claude-")
