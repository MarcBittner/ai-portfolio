import pytest

from secbase import actions, evaluate, hcl, llm, pipeline, policytests, remediate, rules, service
from secbase.site import CAMPUS_B_TENANTS, build, campus_a, drift, pool_nodes

BMC = "net-bmc-exposure:firewall_rule.allow_bmc_from_tenants"
PATCH = "win-patch-age:windows_ring.prod"


def test_campus_a_has_exactly_the_seeded_findings():
    ids = {f["id"] for f in service.analyze(())["findings"]}
    assert ids == set(evaluate.KEY)


def test_evidence_numbers_are_computed_from_the_state():
    by = {f["rule"]: f["evidence"] for f in service.analyze(())["findings"]}
    assert by["net-bmc-exposure"]["bmc_nodes_reachable"] == 160
    assert by["win-patch-age"] == {"oldest_days": 41, "kbs": ["KB5036893", "KB5034763"], "hosts": 380, "limit_days": 14}
    assert by["obs-security-alerts"]["missing_alerts"] == ["WeightsBucketReadSpike", "PatchRingStale"]
    assert sorted(by["weights-protection"]["missing_controls"]) == ["customer-managed key", "object lock", "versioning"]


def test_drift_separates_security_relevant_from_benign():
    d = {x["resource"]: x["security_relevant"] for x in service.analyze(())["drift"]}
    assert d == {"firewall_rule.allow_bmc_from_tenants": True, "route_table.tenant_b": True, "object_bucket.build_logs": False, "bare_metal_pool.pod2": False}
    desired, actual = campus_a()
    assert len(drift(desired, desired)) == 0 and len(actual) == len(desired) + 1


def test_module_1_4_0_is_clean_and_1_5_0_is_not():
    assert rules.evaluate(build("campus-b", "1.4.0", CAMPUS_B_TENANTS)) == []
    bad = rules.evaluate(build("campus-b", "1.5.0", CAMPUS_B_TENANTS))
    assert [f["rule"] for f in bad] == ["net-bmc-exposure"]


def test_policy_fixture_suite_passes():
    r = policytests.run()
    assert r["failed"] == 0 and r["total"] == 14


def test_blast_radius_gate_blocks_oversized_changes():
    d = service.finding_detail((), PATCH)
    opts = {o["id"]: o for o in d["options"]}
    assert opts["approve-all-now"]["blast"]["hosts_disrupted"] == 380 and not opts["approve-all-now"]["gate"]["allowed"]
    assert opts["staged-waves"]["gate"]["allowed"] and d["recommended"] == "staged-waves"
    comp = {o["id"]: o for o in service.finding_detail((), "weights-protection:object_bucket.weights_tenant_b")["options"]}["compliance-lock"]
    assert not comp["gate"]["allowed"] and "cannot be rolled back" in comp["gate"]["reasons"]


def test_ineffective_option_is_detected_by_retest():
    d = service.finding_detail((), "net-tenant-isolation:route_table.tenant_b")
    deny = next(o for o in d["options"] if o["id"] == "add-deny-rule")
    assert not deny["cleared"]
    assert d["options"][-1]["id"] != d["recommended"]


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
    d = service.finding_detail((), PATCH)
    led = actions.Ledger()
    ok = next(o for o in d["options"] if o["id"] == "staged-waves")
    blocked = next(o for o in d["options"] if o["id"] == "approve-all-now")
    with pytest.raises(actions.ApprovalError):
        led.decide("s", PATCH, ok, "approve", " ")
    with pytest.raises(actions.ApprovalError, match="blast-radius"):
        led.decide("s", PATCH, blocked, "approve", "release lead")
    e1 = led.decide("s", PATCH, ok, "approve", "release lead")
    assert e1["prev"] == "0" * 16 and led.applied("s") == ((PATCH, "staged-waves"),)
    with pytest.raises(actions.ApprovalError, match="already"):
        led.decide("s", PATCH, ok, "approve", "release lead")
    e2 = led.decide("s", "other", ok, "reject", "release lead")
    assert e2["prev"] == e1["hash"] and led.applied("s") == ((PATCH, "staged-waves"),)


def test_pipeline_outcomes():
    assert pipeline.run("clean")["outcome"] == "promoted" and pipeline.run("clean")["created"] == 26
    b = pipeline.run("bad-module")
    assert b["outcome"] == "blocked:policy-tests" and b["created"] == 0 and [s["status"] for s in b["stages"]][2:] == ["skipped"] * 4
    r = pipeline.run("provider-surprise")
    assert r["outcome"] == "rolled_back:verify" and r["blast_nodes"] == 48 and r["stages"][-1]["stage"] == "rollback"
    assert pool_nodes(build("campus-b", "1.4.0", CAMPUS_B_TENANTS)) == 96


def test_hcl_render_and_diff():
    r = hcl.render({"type": "t", "name": "n", "a": [1, 2], "b": {"x": True}, "c": None, "d": [{"k": "v"}]})
    assert 'resource "t" "n" {' in r and "a = [1, 2]" in r and "b = { x = true }" in r and "c = null" in r
    assert "+  a = 2" in hcl.unified("f.tf", "  a = 1\n", "  a = 2\n").replace("+  a = 2", "+  a = 2")
    assert hcl.unified("f.tf", "", "x\n").startswith("--- /dev/null")


def test_apply_does_not_mutate_input():
    _, actual = campus_a()
    before = repr(actual)
    remediate.apply(actual, [{"op": "delete", "id": "firewall_rule.allow_bmc_from_tenants"}])
    assert repr(actual) == before


def test_eval_passes_and_gate_fails_when_key_is_broken(monkeypatch):
    assert evaluate.run()["passed"]
    monkeypatch.setitem(evaluate.KEY, BMC, {**evaluate.KEY[BMC], "recommended": "narrow-source"})
    assert not evaluate.run()["passed"]


def test_llm_grounding_rejects_new_numbers_and_apply_claims():
    facts = "Plan: 0 to add, 1 to change, 0 to destroy. 20 hosts disrupted."
    assert llm.grounded("One change, 20 hosts disrupted.", facts)
    assert not llm.grounded("One change, 25 hosts disrupted.", facts)
    assert not llm.grounded("The change was applied to 20 hosts.", facts)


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
