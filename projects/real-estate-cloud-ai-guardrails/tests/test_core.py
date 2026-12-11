import pytest

from secbase import actions, evaluate, hcl, llm, pipeline, policytests, remediate, rules, service
from secbase.site import PIPELINE_CELLS, build, drift, prod_us, total_properties

SSH = "net-exposure:security_group.bastion_ssh_temp"
ETL = "iam-wildcard:iam_role.property_etl"
TRAIL = "trail-coverage:cloudtrail.org_trail"


def test_prod_us_has_exactly_the_seeded_findings():
    ids = {f["id"] for f in service.analyze(())["findings"]}
    assert ids == set(evaluate.KEY)


def test_evidence_is_computed_from_the_state():
    by = {f["rule"]: f["evidence"] for f in service.analyze(())["findings"]}
    assert by["net-exposure"] == {"sources": ["0.0.0.0/0"], "ports": [22], "hosts_reachable": 12}
    assert by["iam-wildcard"] == {"actions": ["s3:*"], "resource_scope": "*", "boundary": "none"}
    assert by["llm-resident-data"]["properties_enabled"] == 800 and len(by["llm-resident-data"]["missing_controls"]) == 3
    assert by["trail-coverage"]["missing"] == ["log file validation", "data events for resident_records", "data events for property_exports"]
    assert sorted(by["s3-resident-data"]["missing_controls"]) == ["TLS-only policy", "access logging", "customer-managed key", "versioning"]


def test_dashboard_numbers():
    a = service.analyze(())
    assert a["severity"] == {"critical": 3, "high": 3, "medium": 1}
    assert a["owners"] == {"ai-product": 2, "data-platform": 3, "platform-security": 2}
    assert a["sla_days"] == {"critical": 7, "high": 30, "medium": 90}
    assert {x["family"]: x["status"] for x in a["families"]} == {"network": "fail", "data": "fail", "tenant isolation": "fail", "identity": "fail", "AI features": "fail", "detection": "fail"}
    assert all(f["due_days"] == a["sla_days"][f["severity"]] for f in a["findings"])


def test_drift_separates_security_relevant_from_benign():
    d = {x["resource"]: x["security_relevant"] for x in service.analyze(())["drift"]}
    assert d == {"security_group.bastion_ssh_temp": True, "iam_role.property_etl": True, "rds_instance.analytics_db": True, "s3_bucket.build_logs": False, "ecs_service.app": False}
    desired, actual = prod_us()
    assert len(drift(desired, desired)) == 0 and len(actual) == len(desired) + 1


def test_module_2_4_0_is_clean_and_2_5_0_is_not():
    assert rules.evaluate(build("staging-b", "2.4.0", PIPELINE_CELLS)) == []
    bad = rules.evaluate(build("staging-b", "2.5.0", PIPELINE_CELLS))
    assert [f["rule"] for f in bad] == ["net-exposure"]


def test_policy_fixture_suite_passes():
    r = policytests.run()
    assert r["failed"] == 0 and r["total"] == 20


def test_blast_radius_gate_blocks_oversized_and_irreversible_changes():
    opts = {o["id"]: o for o in service.finding_detail((), SSH)["options"]}
    assert opts["drop-all-admin-rules"]["blast"]["properties_disrupted"] == 2000 and not opts["drop-all-admin-rules"]["gate"]["allowed"]
    assert opts["remove-rule"]["gate"]["allowed"]
    comp = {o["id"]: o for o in service.finding_detail((), "s3-resident-data:s3_bucket.property_exports")["options"]}["compliance-lock"]
    assert not comp["gate"]["allowed"] and "cannot be rolled back" in comp["gate"]["reasons"]


def test_ineffective_option_is_detected_by_retest():
    d = service.finding_detail((), ETL)
    boundary = next(o for o in d["options"] if o["id"] == "add-boundary")
    assert not boundary["cleared"] and boundary["gate"]["allowed"] and d["recommended"] == "restore-policy"
    t = {o["id"]: o["cleared"] for o in service.finding_detail((), TRAIL)["options"]}
    assert t == {"data-events-and-validation": True, "validation-only": False}


def test_blocked_option_that_clears_is_still_not_recommended():
    d = service.finding_detail((), "rds-exposure:rds_instance.analytics_db")
    snap = next(o for o in d["options"] if o["id"] == "restore-from-snapshot")
    assert snap["cleared"] and not snap["gate"]["allowed"] and d["recommended"] == "make-private"


def test_recommended_fix_clears_and_adds_nothing():
    for fid in evaluate.KEY:
        d = service.finding_detail((), fid)
        best = next(o for o in d["options"] if o["id"] == d["recommended"])
        assert best["cleared"] and best["introduced"] == [] and best["gate"]["allowed"]
        assert best["diff"].startswith(("--- ", "--- /dev/null"))


def test_apply_all_recommended_leaves_no_findings():
    applied = tuple((fid, k["recommended"]) for fid, k in evaluate.KEY.items())
    assert service.analyze(applied)["findings"] == []
    assert service.analyze(applied)["drift"] and all(not d["security_relevant"] for d in service.analyze(applied)["drift"])


def test_ledger_requires_named_approver_and_refuses_blocked_option():
    d = service.finding_detail((), SSH)
    led = actions.Ledger()
    ok = next(o for o in d["options"] if o["id"] == "remove-rule")
    blocked = next(o for o in d["options"] if o["id"] == "drop-all-admin-rules")
    with pytest.raises(actions.ApprovalError):
        led.decide("s", SSH, ok, "approve", " ")
    with pytest.raises(actions.ApprovalError, match="blast-radius"):
        led.decide("s", SSH, blocked, "approve", "release lead")
    e1 = led.decide("s", SSH, ok, "approve", "release lead")
    assert e1["prev"] == "0" * 16 and led.applied("s") == ((SSH, "remove-rule"),)
    with pytest.raises(actions.ApprovalError, match="already"):
        led.decide("s", SSH, ok, "approve", "release lead")
    e2 = led.decide("s", "other", ok, "reject", "release lead")
    assert e2["prev"] == e1["hash"] and led.applied("s") == ((SSH, "remove-rule"),)


def test_pipeline_outcomes():
    assert pipeline.run("clean")["outcome"] == "promoted" and pipeline.run("clean")["created"] == 19
    b = pipeline.run("bad-module")
    assert b["outcome"] == "blocked:policy-tests" and b["created"] == 0 and [s["status"] for s in b["stages"]][2:] == ["skipped"] * 4
    r = pipeline.run("provider-surprise")
    assert r["outcome"] == "rolled_back:verify" and r["blast_properties"] == 40 and r["stages"][-1]["stage"] == "rollback"
    assert total_properties(build("staging-b", "2.4.0", PIPELINE_CELLS)) == 100


def test_hcl_render_and_diff():
    r = hcl.render({"type": "t", "name": "n", "a": [1, 2], "b": {"x": True}, "c": None, "d": [{"k": "v"}]})
    assert 'resource "t" "n" {' in r and "a = [1, 2]" in r and "b = { x = true }" in r and "c = null" in r
    assert "+  a = 2" in hcl.unified("f.tf", "  a = 1\n", "  a = 2\n").replace("+  a = 2", "+  a = 2")
    assert hcl.unified("f.tf", "", "x\n").startswith("--- /dev/null")


def test_apply_does_not_mutate_input():
    _, actual = prod_us()
    before = repr(actual)
    remediate.apply(actual, [{"op": "delete", "id": "security_group.bastion_ssh_temp"}])
    assert repr(actual) == before


def test_eval_passes_and_gate_fails_when_key_is_broken(monkeypatch):
    assert evaluate.run()["passed"]
    monkeypatch.setitem(evaluate.KEY, SSH, {**evaluate.KEY[SSH], "recommended": "narrow-source"})
    assert not evaluate.run()["passed"]


def test_llm_grounding_rejects_new_numbers_and_apply_claims():
    facts = "Plan: 0 to add, 1 to change, 0 to destroy. 20 properties disrupted."
    assert llm.grounded("One change, 20 properties disrupted.", facts)
    assert not llm.grounded("One change, 25 properties disrupted.", facts)
    assert not llm.grounded("The change was applied to 20 properties.", facts)


def test_narrate_offline_without_gateway(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    n = llm.narrate("facts 1", "template 1")
    assert n.text == "template 1" and n.tier == "offline"


def test_narrate_uses_gateway_reply_and_rejects_bad_one(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")
    monkeypatch.setattr(llm, "_gateway", lambda p, v, m: ("Scope is 1 resource.", "fallback", "small model"))
    assert llm.narrate("1 resource", "tpl").text == "Scope is 1 resource."
    monkeypatch.setattr(llm, "_gateway", lambda p, v, m: ("Scope is 9 resources.", "fallback", "small model"))
    n = llm.narrate("1 resource", "tpl")
    assert n.text == "tpl" and not n.grounded
