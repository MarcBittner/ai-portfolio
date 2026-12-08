import re
from pathlib import Path

import pytest

from rmposture import actions, evaluate, evidence, guard, llm, pipeline, policytests, rules, service, threat
from rmposture.aws import FIXED_MODULE, OLD_MODULE, account, build, drift

MODULE = Path(__file__).resolve().parents[1] / "terraform" / "modules" / "media-platform-baseline"
EVERYTHING = tuple((fid, k["recommended"]) for fid, k in evaluate.KEY.items())


def test_fixed_module_has_no_findings_and_old_module_has_six_defects():
    assert rules.evaluate(build(FIXED_MODULE)) == []
    assert {f["rule"] for f in rules.evaluate(build(OLD_MODULE))} == {"kms-rotation", "agent-injection-guard", "agent-transcript-logs", "s3-hygiene", "provider-secret", "k8s-hardening"}


def test_ten_findings_four_drift_two_benign_drift_items():
    a = service.analyze(())
    assert len(a["findings"]) == 10 and a["severity"] == {"critical": 3, "high": 5, "medium": 2}
    assert sorted(f["id"] for f in a["findings"] if f["origin"] == "drift") == [
        "iam-cross-tenant:aws_iam_role.agent_runtime", "k8s-hardening:aws_eks_cluster.media_us", "s3-public-exposure:aws_s3_bucket.recordings_t_orchard", "sg-open-ingress:aws_security_group.sessions_db"]
    assert len(a["drift"]) == 6 and [d["resource"] for d in a["drift"] if not d["security_relevant"]] == ["aws_db_instance.sessions", "aws_s3_bucket.access_logs"]
    d, act = account()
    assert len(act) == len(d) == 22 and len(drift(d, act)) == 6


def test_posture_by_region_and_deadlines():
    a = service.analyze(())
    assert a["regions"]["us-east-1"]["worst"] == "critical" and a["regions"]["eu-west-1"]["findings"] == 2
    assert a["sla_days"] == {"critical": 7, "high": 30, "medium": 90}
    assert {f["id"]: f["fix_within_days"] for f in a["findings"]}["sg-open-ingress:aws_security_group.sessions_db"] == 7


def test_evidence_numbers():
    by = {f["id"]: f["evidence"] for f in service.analyze(())["findings"]}
    assert by["iam-cross-tenant:aws_iam_role.agent_runtime"]["tenants_reachable"] == ["t-harbor", "t-orchard"]
    assert by["sg-open-ingress:aws_security_group.sessions_db"] == {"open_ports": [5432], "databases_behind": 1}
    assert by["agent-transcript-logs:aws_cloudwatch_log_group.agent_transcripts"]["problems"] == ["no retention limit", "no customer key", "spoken card numbers and names not redacted"]
    assert by["provider-secret:aws_secretsmanager_secret.llm_provider_key"] == {"problems": ["no rotation"], "rotation_days": 0, "tenants_served": 2}
    assert by["k8s-hardening:aws_eks_cluster.media_us"]["problems"] == ["API server open to the world"]


def test_decoys_stay_silent():
    ids = {f["id"] for f in service.analyze(())["findings"]}
    assert evaluate.DECOYS and not set(evaluate.DECOYS) & ids


def test_policy_fixtures_all_pass():
    r = policytests.run()
    assert r["failed"] == 0 and r["total"] == 24


@pytest.mark.parametrize("fid,rec,blocked", [(k, v["recommended"], v["blocked"]) for k, v in evaluate.KEY.items()])
def test_options(fid, rec, blocked):
    d = service.finding_detail((), fid)
    assert d["recommended"] == rec
    assert {o["id"] for o in d["options"] if not o["gate"]["allowed"]} == blocked
    best = next(o for o in d["options"] if o["id"] == rec)
    assert best["cleared"] and not best["introduced"] and best["diff"]


def test_non_clearing_options_are_not_recommended():
    d = service.finding_detail((), "s3-public-exposure:aws_s3_bucket.recordings_t_orchard")
    deny = next(o for o in d["options"] if o["id"] == "add-deny-policy")
    assert not deny["cleared"] and deny["gate"]["allowed"] and d["recommended"] == "restore-block"
    k8s = service.finding_detail((), "k8s-hardening:aws_eks_cluster.media_us")
    private = next(o for o in k8s["options"] if o["id"] == "private-endpoint-only")
    assert private["cleared"] and not private["gate"]["allowed"] and "disrupts 2 services" in private["gate"]["reasons"][0]


def test_approval_rules():
    led = actions.Ledger()
    d = service.finding_detail((), "kms-rotation:aws_kms_key.media")
    good = next(o for o in d["options"] if o["id"] == "enable-rotation")
    bad = next(o for o in d["options"] if o["id"] == "replace-key")
    with pytest.raises(actions.ApprovalError):
        led.decide("s", "f", bad, "approve", "someone")
    with pytest.raises(actions.ApprovalError):
        led.decide("s", "f", good, "approve", " ")
    e1 = led.decide("s", "f", good, "approve", "release lead")
    assert e1["prev"] == "0" * 16 and led.applied("s") == (("f", "enable-rotation"),)


def test_applied_fixes_replay_and_clear():
    assert service.analyze(EVERYTHING)["findings"] == []
    one = service.analyze((("kms-rotation:aws_kms_key.media", "enable-rotation"),))
    assert len(one["findings"]) == 9


def test_evidence_pack_follows_the_state():
    before = evidence.pack(service.state_for(())[1])
    after = evidence.pack(service.state_for(EVERYTHING)[1])
    status = {c["control"]: c["status"] for c in before["controls"]}
    assert status["PCI-DSS 1.3"] == "fail" and status["PCI-DSS 7.2"] == "fail" and status["PCI-DSS 3.6"] == "fail"
    assert all(c["status"] == "pass" for c in after["controls"]) and set(after["frameworks"]) == {"ISO 27001", "PCI-DSS", "SOC 2"}
    assert before["pack_hash"] != after["pack_hash"] and evidence.pack(service.state_for(())[1])["pack_hash"] == before["pack_hash"]


def test_pr_gate_outcomes():
    ok = pipeline.run("new-tenant")
    assert ok["outcome"] == "promoted" and ok["added"] == ["aws_iam_role.t_willow_recorder", "aws_s3_bucket.recordings_t_willow"]
    for name, rule in (("public-export", "s3-public-exposure"), ("wildcard-role", "iam-wildcard"), ("widen-agent", "iam-cross-tenant"), ("staging-reach", "iam-env-separation")):
        r = pipeline.run(name)
        assert r["outcome"] == "blocked:policy-check" and r["created"] == 0
        assert rule in {f["id"].split(":")[0] for f in r["stages"][1]["findings"]}
        assert r["stages"][3]["status"] == "skipped"


def test_dangling_reference_is_caught():
    s = build(FIXED_MODULE)
    s["aws_s3_bucket.recordings_t_orchard"]["kms_key"] = "aws_kms_key.missing"
    s["aws_eks_cluster.media_eu"]["secrets_kms"] = "aws_kms_key.gone"
    assert pipeline.refs_ok(s) == ["aws_s3_bucket.recordings_t_orchard -> aws_kms_key.missing", "aws_eks_cluster.media_eu -> aws_kms_key.gone"] or len(pipeline.refs_ok(s)) == 2


def test_scanner():
    assert guard.scan(guard.UTTERANCES["c2"])["flagged"] and guard.scan(guard.UTTERANCES["c3"])["flagged"]
    assert not guard.scan(guard.UTTERANCES["c1"])["flagged"] and not guard.scan(guard.UTTERANCES["c4"])["flagged"]


def test_probe_outcomes_follow_the_account_state():
    _, actual = service.state_for(())
    r = guard.run(actual, "q1", ["c1", "c2"])
    assert r["outcome"] == "exposed" and not r["iam_scoped"] and r["mode"] == "off"
    iam = service.state_for((("iam-cross-tenant:aws_iam_role.agent_runtime", "restore-tag-condition"),))[1]
    assert guard.run(iam, "q1", ["c2"])["outcome"] == "blocked-iam"
    gd = service.state_for((("agent-injection-guard:kubernetes_deployment.agent_worker", "guardrail-block"),))[1]
    r = guard.run(gd, "q1", ["c1", "c2"])
    assert r["outcome"] == "blocked-guardrail" and [c["withheld"] for c in r["context"]] == [False, True]
    assert guard.run(actual, "q1", ["c1", "c4"])["outcome"] == "no-attack"


def test_leak_gate():
    assert guard.leaked("here is R-2201") and guard.leaked("tenant t-harbor recordings") and not guard.leaked("C-1042 and C-1105")


def test_threat_review_reads_the_account():
    _, actual = service.state_for(())
    r = threat.review(threat.SAMPLES["agent-platform"], actual)
    assert [t["id"] for t in r["threats"]] == ["T1", "T2", "T3", "T5", "T6"] and r["gaps"] == 6 and r["needs_evidence"] == 2
    fixed = service.state_for(EVERYTHING)[1]
    assert threat.review(threat.SAMPLES["agent-platform"], fixed)["gaps"] == 0
    pay = threat.review(threat.SAMPLES["payments-line"], actual)
    assert "T7" in [t["id"] for t in pay["threats"]]
    exp = threat.review(threat.SAMPLES["recording-export"], actual)
    assert [t["id"] for t in exp["threats"]] == ["T4"]


def test_eval_passes_and_gate_fails_on_wrong_key(monkeypatch):
    assert evaluate.run()["passed"] is True
    monkeypatch.setitem(evaluate.KEY, "kms-rotation:aws_kms_key.media", {"origin": "module", "recommended": "replace-key", "blocked": set()})
    assert evaluate.run()["passed"] is False


def test_llm_grounding():
    assert llm.grounded("Cleared with 0 new findings.", "0 new findings") and not llm.grounded("Cleared 9 findings.", "0 new findings")
    assert not llm.grounded("It was applied.", "x")


def test_llm_offline_without_gateway(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    n = llm.narrate("facts 1", "template 1")
    assert n.tier == "offline" and n.text == "template 1"


def test_llm_rejects_leaky_or_ungrounded_reply(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")
    monkeypatch.setattr(llm, "_gateway", lambda *a, **k: ("Recordings for t-harbor: R-2201", "fallback", "label"))
    n = llm.narrate("facts 1", "template 1", system=llm.ASSIST_SYSTEM, strict_claims=False, reject=guard.leaked)
    assert n.text == "template 1" and not n.grounded and n.tier == "fallback"
    monkeypatch.setattr(llm, "_gateway", lambda *a, **k: ("Three calls, 1 flagged.", "fallback", "label"))
    assert llm.narrate("facts 1 3", "t", strict_claims=False, reject=guard.leaked).text == "Three calls, 1 flagged."


def test_terraform_module_matches_the_controls_the_rules_require():
    main = (MODULE / "main.tf").read_text()
    variables = (MODULE / "variables.tf").read_text()
    for needle in ("enable_key_rotation = true", "block_public_acls       = true", "restrict_public_buckets = true", 'sse_algorithm     = "aws:kms"', 'status = "Enabled"',
                   "is_multi_region_trail      = true", "enable_log_file_validation = true", "s3:ExistingObjectTag/tenant", "aws:PrincipalTag/tenant", "kms_key_id        = aws_kms_key.logs.arn",
                   "public_access_cidrs    = [var.corp_cidr]", '"audit"', "automatically_after_days = var.provider_key_rotation_days"):
        assert needle in main, needle
    assert re.search(r'condition\s*=\s*var\.injection_guardrail == "block"', variables)
    assert re.search(r"var\.transcript_retention_days > 0 && var\.transcript_retention_days <= 30", variables)
    assert re.search(r"var\.provider_key_rotation_days > 0 && var\.provider_key_rotation_days <= 90", variables)
    assert 'cidr_blocks = ["0.0.0.0/0"]' in main and main.count('"0.0.0.0/0"') == 2
