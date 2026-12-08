import pytest

from poc_assistant.catalog import TESTS, read_only
from poc_assistant.checks import evaluate_test
from poc_assistant.coverage import coverage
from poc_assistant.data import CUSTOMERS, get_customer
from poc_assistant.diagnose import diagnose
from poc_assistant.evaluate import run as run_eval
from poc_assistant.integrate import accepts_request, build_artifact, validate
from poc_assistant.plan import build_plan


@pytest.mark.parametrize("scope", ["s3:PutBucketPolicy", "iam:*", "okta.users.manage", "repo:write", "s3:DeleteObject"])
def test_write_scopes_are_not_read_only(scope):
    assert not read_only(scope)


def test_every_catalog_scope_is_read_only():
    assert all(read_only(s) for t in TESTS.values() for s in t["scopes"])


def test_clean_customer_is_ready_with_validated_coverage():
    c = get_customer("meridian")
    v = validate(c, build_artifact(c))
    assert v["ready"] and not v["failing"]
    assert [x["pct"] for x in v["coverage"]] == [71, 86]


def test_partial_coverage_is_ready_but_reports_manual_controls():
    c = get_customer("tallgrass")
    v = validate(c, build_artifact(c))
    assert v["ready"]
    hipaa = next(x for x in v["coverage"] if x["framework"] == "hipaa")
    manual = {r["control"]: r for r in hipaa["controls"] if r["status"] == "manual"}
    assert "164.312(b)" in manual and manual["164.312(b)"]["unlock"] == ["aws"]
    assert any("scheduler" in f["finding"] for f in v["findings"])


def test_broken_customer_blocked_and_validated_below_potential():
    c = get_customer("harborview")
    v = validate(c, build_artifact(c))
    assert not v["ready"]
    assert {f["connector"] for f in v["failing"]} == {"aws", "github"}
    pot = next(x for x in build_plan(c)["coverage"] if x["framework"] == "soc2")["pct"]
    val = next(x for x in v["coverage"] if x["framework"] == "soc2")["pct"]
    assert val < pot


def test_unrunnable_check_never_counts_toward_coverage():
    c = get_customer("harborview")
    v = validate(c, build_artifact(c))
    soc2 = next(x for x in v["coverage"] if x["framework"] == "soc2")
    cc81 = next(r for r in soc2["controls"] if r["control"] == "CC8.1")
    assert cc81["status"] == "manual"


def test_broken_diagnoses_have_the_right_cause():
    c = get_customer("harborview")
    assert diagnose("\n".join(c["logs"]["aws"]))["cause"] == "scp_explicit_deny"
    assert diagnose("\n".join(c["logs"]["github"]))["cause"] == "sso_not_authorized"
    d = diagnose("\n".join(c["logs"]["aws"]))
    assert "iam:GenerateCredentialReport" in d["fix"] and d["evidence"][0]["n"] == 2


def test_clean_logs_are_healthy_and_noise_is_inconclusive():
    assert diagnose("\n".join(get_customer("meridian")["logs"]["aws"]))["cause"] == "healthy"
    assert diagnose("connector poll timeout")["cause"] == "inconclusive"


def test_checks_report_findings_and_errors():
    r = evaluate_test("aws.mfa", {"status": 200, "body": [{"user": "x", "password_enabled": True, "mfa_active": False}]})
    assert r["outcome"] == "fail" and "x" in r["findings"][0]
    assert evaluate_test("aws.mfa", {"status": 403, "body": {}})["reason"] == "http_error"
    assert evaluate_test("aws.mfa", None)["reason"] == "no_sample"
    assert evaluate_test("aws.mfa", {"status": 200, "body": [{"user": "x"}]})["reason"] == "malformed"


def test_plan_risks_are_sourced_and_derived_from_notes():
    for cid in CUSTOMERS:
        plan = build_plan(get_customer(cid))
        assert plan["risks"] and all(r["sources"] for r in plan["risks"])
        assert plan["tasks"][0]["owner"] == "Solutions Engineer"
    ids = {r["id"] for r in build_plan(get_customer("harborview"))["risks"]}
    assert {"scp", "saml", "deadline"} <= ids


def test_coverage_counts():
    c = get_customer("tallgrass")
    cov = coverage(c, "hipaa")
    assert (cov["automated"], cov["total"], cov["pct"]) == (2, 5, 40)


def test_request_guard():
    asked = {"a:Read", "b:List"}
    assert accepts_request("read-only: a:Read and b:List", asked)
    assert not accepts_request("read-only: a:Read", asked)
    assert not accepts_request("read-only: a:Read b:List iam:GetCredentialReport", asked | set())
    assert not accepts_request("We need admin access", asked)


def test_eval_gate_passes_and_reproduces():
    a, b = run_eval(), run_eval()
    assert a == b and a["gate_pass"]
    assert a["validator"]["false_ready"] == 0
