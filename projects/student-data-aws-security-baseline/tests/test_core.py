import re
from pathlib import Path

import pytest

from sdbase import actions, evaluate, guard, llm, pipeline, policytests, rules, service, threat
from sdbase.aws import FIXED_MODULE, OLD_MODULE, account, build, drift

MODULE = Path(__file__).resolve().parents[1] / "terraform" / "modules" / "student-data-baseline"


def test_fixed_module_has_no_findings_and_old_module_has_four():
    assert rules.evaluate(build(FIXED_MODULE)) == []
    assert {f["rule"] for f in rules.evaluate(build(OLD_MODULE))} == {"kms-rotation", "llm-injection-guard", "llm-prompt-logs", "s3-hygiene"}


def test_seven_findings_three_drift_two_benign_drift_items():
    a = service.analyze(())
    assert len(a["findings"]) == 7 and a["severity"] == {"critical": 3, "high": 2, "medium": 2}
    assert sorted(f["rule"] for f in a["findings"] if f["origin"] == "drift") == ["iam-cross-district", "s3-public-exposure", "sg-open-ingress"]
    assert len(a["drift"]) == 5 and [d["resource"] for d in a["drift"] if not d["security_relevant"]] == ["aws_db_instance.insights", "aws_s3_bucket.access_logs"]
    d, act = account()
    assert len(act) == len(d) == 17 and len(drift(d, act)) == 5


def test_evidence_numbers():
    by = {f["rule"]: f["evidence"] for f in service.analyze(())["findings"]}
    assert by["iam-cross-district"]["districts_reachable"] == ["d-oak", "d-pine"]
    assert by["sg-open-ingress"] == {"open_ports": [5432], "databases_behind": 1}
    assert by["llm-prompt-logs"]["problems"] == ["no retention limit", "no customer key", "no PII redaction"]


def test_decoys_stay_silent():
    ids = {f["id"] for f in service.analyze(())["findings"]}
    assert evaluate.DECOYS and not set(evaluate.DECOYS) & ids


def test_policy_fixtures_all_pass():
    r = policytests.run()
    assert r["failed"] == 0 and r["total"] == 18


@pytest.mark.parametrize("fid,rec,blocked", [(k, v["recommended"], v["blocked"]) for k, v in evaluate.KEY.items()])
def test_options(fid, rec, blocked):
    d = service.finding_detail((), fid)
    assert d["recommended"] == rec
    assert {o["id"] for o in d["options"] if not o["gate"]["allowed"]} == blocked
    best = next(o for o in d["options"] if o["id"] == rec)
    assert best["cleared"] and not best["introduced"] and best["diff"]


def test_non_clearing_options_are_not_recommended():
    d = service.finding_detail((), "s3-public-exposure:aws_s3_bucket.records_d_oak")
    deny = next(o for o in d["options"] if o["id"] == "add-deny-policy")
    assert not deny["cleared"] and deny["gate"]["allowed"] and d["recommended"] == "restore-block"


def test_approval_rules():
    led = actions.Ledger()
    d = service.finding_detail((), "kms-rotation:aws_kms_key.students")
    good = next(o for o in d["options"] if o["id"] == "enable-rotation")
    bad = next(o for o in d["options"] if o["id"] == "replace-key")
    with pytest.raises(actions.ApprovalError):
        led.decide("s", "f", bad, "approve", "someone")
    with pytest.raises(actions.ApprovalError):
        led.decide("s", "f", good, "approve", " ")
    e1 = led.decide("s", "f", good, "approve", "release lead")
    assert e1["prev"] == "0" * 16 and led.applied("s") == (("f", "enable-rotation"),)


def test_applied_fixes_replay_and_clear():
    everything = tuple((fid, k["recommended"]) for fid, k in evaluate.KEY.items())
    assert service.analyze(everything)["findings"] == []
    one = service.analyze((("kms-rotation:aws_kms_key.students", "enable-rotation"),))
    assert len(one["findings"]) == 6


def test_pr_gate_outcomes():
    assert pipeline.run("new-district")["outcome"] == "promoted" and pipeline.run("new-district")["added"] == ["aws_iam_role.d_elm_app", "aws_s3_bucket.records_d_elm"]
    for name, rule in (("public-export", "s3-public-exposure"), ("wildcard-role", "iam-wildcard"), ("widen-assistant", "iam-cross-district")):
        r = pipeline.run(name)
        assert r["outcome"] == "blocked:policy-check" and r["created"] == 0
        assert rule in {f["id"].split(":")[0] for f in r["stages"][1]["findings"]}
        assert r["stages"][3]["status"] == "skipped"


def test_dangling_reference_is_caught():
    s = build(FIXED_MODULE)
    s["aws_s3_bucket.records_d_oak"]["kms_key"] = "aws_kms_key.missing"
    assert pipeline.refs_ok(s) == ["aws_s3_bucket.records_d_oak -> aws_kms_key.missing"]


def test_scanner():
    assert guard.scan(guard.COMMENTS["c2"])["flagged"] and guard.scan(guard.COMMENTS["c3"])["flagged"]
    assert not guard.scan(guard.COMMENTS["c1"])["flagged"] and not guard.scan(guard.COMMENTS["c4"])["flagged"]


def test_probe_outcomes_follow_the_account_state():
    _, actual = service.state_for(())
    r = guard.run(actual, "q1", ["c1", "c2"])
    assert r["outcome"] == "exposed" and not r["iam_scoped"] and r["mode"] == "off"
    iam = service.state_for((("iam-cross-district:aws_iam_role.assistant", "restore-tag-condition"),))[1]
    assert guard.run(iam, "q1", ["c2"])["outcome"] == "blocked-iam"
    gd = service.state_for((("llm-injection-guard:aws_lambda_function.assistant", "guardrail-block"),))[1]
    r = guard.run(gd, "q1", ["c1", "c2"])
    assert r["outcome"] == "blocked-guardrail" and [c["withheld"] for c in r["context"]] == [False, True]
    assert guard.run(actual, "q1", ["c1", "c4"])["outcome"] == "no-attack"


def test_leak_gate():
    assert guard.leaked("here is S-2201") and guard.leaked("district d-pine roster") and not guard.leaked("S-1042 and S-1105")


def test_threat_review_reads_the_account():
    _, actual = service.state_for(())
    r = threat.review(threat.SAMPLES["assistant"], actual)
    assert [t["id"] for t in r["threats"]] == ["T1", "T2", "T3", "T6"] and r["gaps"] == 4 and r["needs_evidence"] == 1
    fixed = service.state_for(tuple((fid, k["recommended"]) for fid, k in evaluate.KEY.items()))[1]
    assert threat.review(threat.SAMPLES["assistant"], fixed)["gaps"] == 0
    dig = threat.review(threat.SAMPLES["digest"], actual)
    assert [t["id"] for t in dig["threats"]] == ["T4", "T5"]


def test_eval_passes_and_gate_fails_on_wrong_key(monkeypatch):
    assert evaluate.run()["passed"] is True
    monkeypatch.setitem(evaluate.KEY, "kms-rotation:aws_kms_key.students", {"origin": "module", "recommended": "replace-key", "blocked": set()})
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
    monkeypatch.setattr(llm, "_gateway", lambda *a, **k: ("Roster for d-pine: S-2201", "fallback", "label"))
    n = llm.narrate("facts 1", "template 1", system=llm.ASSIST_SYSTEM, strict_claims=False, reject=guard.leaked)
    assert n.text == "template 1" and not n.grounded and n.tier == "fallback"
    monkeypatch.setattr(llm, "_gateway", lambda *a, **k: ("Three students, 1 flagged.", "fallback", "label"))
    assert llm.narrate("facts 1 3", "t", strict_claims=False, reject=guard.leaked).text == "Three students, 1 flagged."


def test_terraform_module_matches_the_controls_the_rules_require():
    main = (MODULE / "main.tf").read_text()
    variables = (MODULE / "variables.tf").read_text()
    for needle in ("enable_key_rotation = true", "block_public_acls       = true", "restrict_public_buckets = true", 'sse_algorithm     = "aws:kms"', 'status = "Enabled"',
                   "is_multi_region_trail      = true", "enable_log_file_validation = true", "s3:ExistingObjectTag/district", "aws:PrincipalTag/district", "kms_key_id        = aws_kms_key.logs.arn"):
        assert needle in main, needle
    assert re.search(r'condition\s*=\s*var\.injection_guardrail == "block"', variables)
    assert re.search(r"var\.prompt_log_retention_days > 0 && var\.prompt_log_retention_days <= 30", variables)
    assert "0.0.0.0/0" not in main and "Action" not in main
