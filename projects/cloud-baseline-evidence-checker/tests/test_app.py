import datetime as dt

import pytest
from fastapi.testclient import TestClient

from baseline_evidence import evidence, llm, samples
from baseline_evidence.api import app

NOW = dt.datetime(2026, 1, 10, tzinfo=dt.UTC)
EXPECTED_FAILS = {
    "COST-01 aws_instance.license_server", "SEC-01 aws_instance.license_server", "IMG-01 aws_instance.license_server",
    "IMG-01 aws_instance.hpc_login", "NET-01 aws_security_group.hpc_ssh", "IAM-01 aws_iam_policy.job_runner",
    "DATA-01 aws_s3_bucket_public_access_block.cad_exports", "DR-01 aws_db_instance.docs",
    "NET-02 google_compute_firewall.notebook_admin", "IAM-02 google_project_iam_member.analyst",
    "DATA-02 google_storage_bucket.mesh_archive",
}
client = TestClient(app)


def exception(**over):
    base = {"control": "DR-01", "resource": "aws_db_instance.docs", "owner": "R. Reviewer",
            "reason": "Replica holds the data until migration", "expires": "2026-02-01"}
    return {**base, **over}


def test_sample_fails_exactly_the_planted_controls_and_lists_gaps():
    report = evidence.run(samples.before(), now=NOW)
    assert set(report["open"]) == EXPECTED_FAILS
    assert {g["resource"] for g in report["gaps"]} == {"aws_efs_file_system.scratch", "aws_sns_topic.alerts"}
    assert [g["control"] for g in report["recurring"]] == ["IMG-01"]


def test_remediated_plan_closes_every_finding():
    first = evidence.run(samples.before(), now=NOW)
    second = evidence.run(samples.after(), previous=first["open"], now=NOW)
    assert second["summary"]["fail"] == 0
    assert set(second["tracking"]["closed"]) == EXPECTED_FAILS


def test_removed_resource_is_not_counted_as_closed():
    first = evidence.run(samples.before(), now=NOW)
    doc = samples.before()
    doc["resource_changes"] = [r for r in doc["resource_changes"] if r["address"] != "aws_db_instance.docs"]
    second = evidence.run(doc, previous=first["open"], now=NOW)
    assert second["tracking"]["missing_from_plan"] == ["DR-01 aws_db_instance.docs"]
    assert second["tracking"]["closed"] == []


def test_secret_value_never_appears_in_evidence():
    assert "example-not-real-123" not in str(evidence.run(samples.before(), now=NOW))


def test_exception_is_recorded_not_passed():
    report = evidence.run(samples.before(), exceptions=[exception()], now=NOW)
    record = next(r for r in report["records"] if r["control"] == "DR-01")
    assert record["result"] == "excepted" and record["exception"]["owner"] == "R. Reviewer"


@pytest.mark.parametrize("over", [{"owner": ""}, {"reason": "later"}, {"expires": "2026-01-01"}, {"expires": "2027-01-01"}])
def test_weak_exceptions_are_refused(over):
    with pytest.raises(evidence.ExceptionRefused):
        evidence.run(samples.before(), exceptions=[exception(**over)], now=NOW)


def test_edited_record_breaks_the_chain():
    records = evidence.run(samples.before(), now=NOW)["records"]
    assert evidence.verify(records)["intact"]
    records[3]["result"] = "pass" if records[3]["result"] != "pass" else "fail"
    assert evidence.verify(records) == {"intact": False, "broken_at": 4, "checked": len(records)}


def test_api_check_explain_and_bad_input(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert client.get("/health").json()["status"] == "ok"
    plan = client.get("/api/sample/before").json()
    assert client.post("/api/check", json={"plan": plan}).json()["summary"]["fail"] == len(EXPECTED_FAILS)
    out = client.post("/api/explain", json={"plan": plan, "control": "DR-01", "resource": "aws_db_instance.docs"}).json()
    assert out["tier"] == "offline" and "aws_db_instance.docs" in out["text"]
    assert client.post("/api/check", json={"plan": {"nope": 1}}).status_code == 422


def test_model_reply_with_invented_number_is_rejected(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.invalid")
    monkeypatch.setattr(llm, "_gateway", lambda *_: ("You will lose 9999 files.", "fallback", "small model"))
    out = llm.explain("Backups", "aws_db_instance.docs", "7 or more", {"backup_retention_period": 1})
    assert not out.grounded and "9999" not in out.text
