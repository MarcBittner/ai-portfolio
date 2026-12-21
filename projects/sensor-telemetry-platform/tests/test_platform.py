from sensor_platform import audit, explain, planreview, platform_review


def test_seed_platform_has_blocked_api_auth_with_alternative():
    state = platform_review.seed_state()
    findings = platform_review.findings(state)
    api = next(f for f in findings if f["kind"] == "api_no_auth")
    assert api["blast"]["blocked"] is True
    assert api["alternative"]["id"] == "api_auth_report_only"
    assert api["alternative"]["blast"]["blocked"] is False
    assert api["alternative"]["id"] in platform_review.CHANGES


def test_staged_api_auth_then_enforce_clears_finding():
    state = platform_review.seed_state()
    state = platform_review.apply_change(state, "api_auth_report_only")
    api = next(f for f in platform_review.findings(state) if f["kind"] == "api_no_auth")
    assert api["blast"]["blocked"] is False
    assert api["id"] == "api_auth_enforce"
    state = platform_review.apply_change(state, "api_auth_enforce")
    assert not [f for f in platform_review.findings(state) if f["kind"] == "api_no_auth"]


def test_applying_every_change_clears_all_findings():
    state = platform_review.seed_state()
    for change in ("api_auth_report_only", "api_auth_enforce", "dlq", "iam_scope", "store_kms",
                   "device_certs", "alarms", "archive_lifecycle", "registry_pitr"):
        state = platform_review.apply_change(state, change)
    assert platform_review.findings(state) == []
    s = platform_review.summary(state)
    assert s["controls_ok"] == s["controls_total"]
    assert s["open_findings"] == 0
    tf = platform_review.hcl(state)
    assert 'resource "aws_sqs_queue" "telemetry_dlq"' in tf
    assert 'enable_key_rotation = true' in tf
    assert 'throttling_rate_limit = 50' in tf
    assert 'storage_class = "GLACIER_IR"' in tf
    assert 'point_in_time_recovery { enabled = true }' in tf


def test_terraform_reflects_seed_gaps():
    tf = platform_review.hcl(platform_review.seed_state())
    assert 'actions   = ["*"]' in tf
    assert "telemetry_dlq" not in tf
    assert "aws_kms_key" not in tf
    assert "aws_cloudwatch_metric_alarm" not in tf


def test_plan_review_blocks_unsafe_release():
    r = planreview.review(planreview.SAMPLES["consumer-release-unsafe"]["plan"])
    assert r["verdict"] == "block"
    assert {"unpinned_image", "skip_tests", "wildcard_iam", "no_alarm", "retention_unset"} <= set(r["rules"])
    assert all(f["line"] >= 1 for f in r["findings"])


def test_plan_review_passes_safe_release():
    r = planreview.review(planreview.SAMPLES["consumer-release-safe"]["plan"])
    assert r["verdict"] == "pass"
    assert r["findings"] == []


def test_plan_review_blocks_stateful_replace_and_flags_bypass():
    r = planreview.review(planreview.SAMPLES["table-replace"]["plan"])
    assert r["verdict"] == "block"
    assert "stateful_replace" in r["rules"]
    r2 = planreview.review(planreview.SAMPLES["archive-bypass"]["plan"])
    assert r2["verdict"] == "block"
    assert {"bypass_window", "public_bucket"} <= set(r2["rules"])


def test_explain_validator_rejects_new_numbers():
    allowed = explain.numbers("controls 13 to 15, findings 6 to 4")
    assert explain.valid("Controls moved from 13 to 15.", allowed, True)
    assert not explain.valid("Controls moved from 13 to 19.", allowed, True)
    rec = platform_review.findings(platform_review.seed_state())[0]
    assert explain.allowed_numbers(rec)
    assert explain.explain(rec, use_llm=False)["source"].startswith("offline rules")


def test_audit_chain_detects_tampering():
    log = audit.AuditLog()
    log.append("query", "STN-001/co2_ppm/raw", "role=analyst, points=10")
    log.append("retention applied", "3/5/30", "dropped raw=14")
    assert log.verify()["ok"] is True
    log.entries[0]["detail"] = "role=admin, points=10"
    v = log.verify()
    assert v["ok"] is False
    assert v["broken_at"] == 1
