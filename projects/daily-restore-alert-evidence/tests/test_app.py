import copy
import json

from fastapi.testclient import TestClient

from restore_evidence import job, llm
from restore_evidence.api import app
from restore_evidence.estate import BY_KEY, STANDARD
from restore_evidence.restore import restore_test, take_backup

client = TestClient(app)
DAY = "2026-03-10"


def by(report, env, check):
    return next(r for r in report["records"] if r["environment"] == env and r["check"] == check)


def test_healthy_day_proves_every_environment():
    report = job.run_day(DAY, {})
    assert report["summary"] == {"pass": 8, "fail": 0, "unproven": 0}
    assert {p["state"] for p in report["posture"]} == {"proven"}


def test_a_backup_missing_rows_restores_but_fails():
    env = BY_KEY["casework"]
    out = restore_test(env, take_backup(env, DAY, {"short_dump"}), {"short_dump"})
    assert out["observed"]["restored_rows"]["audit_log"] < out["required"]["rows"]["audit_log"]
    assert any("audit_log" in p for p in out["problems"])


def test_cut_off_file_does_not_restore():
    report = job.run_day(DAY, {"grants": ["corrupt_file"]})
    assert "would not restore" in by(report, "grants", "restore")["problems"][0]


def test_missing_result_is_unproven_not_passed():
    report = job.run_day(DAY, {"records": ["collector_down"]})
    assert report["summary"]["unproven"] == 2
    assert next(p for p in report["posture"] if p["environment"] == "records")["state"] == "unproven"


def test_client_override_only_changes_that_client():
    assert BY_KEY["grants"].targets["rto_minutes"] == 60
    assert BY_KEY["benefits"].targets == STANDARD


def test_every_fault_is_caught_by_the_right_check_only():
    assert job.evaluate()["passed"]


def test_chain_detects_an_edit():
    records = job.run_day(DAY, job.SAMPLES["bad_day"]["faults"])["records"]
    assert job.verify(records)["intact"]
    edited = copy.deepcopy(records)
    edited[2]["status"] = "pass" if edited[2]["status"] != "pass" else "fail"
    assert job.verify(edited) == {"intact": False, "broken_at": 3, "checked": 3}


def test_chain_survives_a_browser_round_trip():
    records = job.run_day(DAY, {"casework": ["stale_backup"]})["records"]
    as_browser = json.loads(json.dumps(records), parse_float=lambda x: int(float(x)) if float(x).is_integer() else float(x))
    assert job.verify(as_browser)["intact"]


def test_oscal_marks_failed_and_unproven_as_not_satisfied():
    report = job.run_day(DAY, job.SAMPLES["bad_day"]["faults"])
    result = job.oscal(report)["assessment-results"]["results"][0]
    assert len(result["observations"]) == 8
    bad = sum(len(r["controls"]) for r in report["records"] if r["status"] != "pass")
    assert sum(f["target"]["status"]["state"] == "not-satisfied" for f in result["findings"]) == bad
    json.dumps(result)


def test_model_draft_is_rejected_when_it_weakens_or_invents():
    facts = "found: page arrived after 12 minutes"
    assert llm.rejection("Disable the alert until Monday.", facts)
    assert llm.rejection("The page took 45 minutes.", facts)
    assert llm.rejection("The page took 12 minutes; check the route.", facts) is None


def test_api_walk(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert client.get("/health").json()["status"] == "ok"
    assert "Restore and alert evidence" in client.get("/").text
    faults = job.SAMPLES["bad_day"]["faults"]
    report = client.post("/api/run", json={"faults": faults}).json()
    assert report["summary"] == {"pass": 4, "fail": 2, "unproven": 2}
    assert len(report["history"]) == 14
    note = client.post("/api/note", json={"faults": faults, "environment": "grants", "check": "alert"}).json()
    assert note["used_model"] is False and "legacy-ops" in note["text"]
    assert client.post("/api/note", json={"faults": {}, "environment": "grants", "check": "alert"}).status_code == 404
    assert client.post("/api/run", json={"faults": {"grants": ["nope"]}}).status_code == 422
    assert client.post("/api/verify", json={"records": report["records"]}).json()["intact"]
