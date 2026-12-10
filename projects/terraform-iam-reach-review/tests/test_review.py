import json

import pytest

from iamreach import iam, narrate, samples
from iamreach.__main__ import main
from iamreach.evaluate import run_eval
from iamreach.review import review


def run(scenario, seed=0):
    plan, live = samples.generate(scenario, seed)
    return review(plan, live, "t")


@pytest.mark.parametrize("scenario", samples.SCENARIOS)
@pytest.mark.parametrize("seed", range(3))
def test_labelled_verdicts(scenario, seed):
    assert run(scenario, seed).verdict["decision"] == samples.SCENARIOS[scenario][0]


def test_shared_role_reaches_the_public_service_with_a_full_chain():
    rev = run("shared-role")
    top = rev.findings[0]
    assert top["service"] == "partner-webhook" and top["severity"] == "critical"
    assert len(top["chain"]) == 4
    assert all(c["evidence"] in rev.evidence for f in rev.findings for c in f["chain"])


def test_unread_role_is_never_a_pass():
    rev = run("partial-read")
    assert not rev.findings and rev.gaps and rev.action["status"] == "waiting_for_access"


def test_truncated_page_and_unreadable_policy_are_gaps():
    plan, live = samples.generate("narrow-grant")
    live["roles"]["invoice-runtime"]["truncated"] = True
    assert review(plan, live, "t").verdict["decision"] == "incomplete"
    plan, live = samples.generate("narrow-grant")
    plan["resource_changes"][-1]["change"]["after"]["policy"] = "not json"
    assert review(plan, live, "t").verdict["decision"] == "incomplete"


def test_deny_beats_allow_but_a_conditional_deny_does_not():
    allow = iam.Statement("Allow", ("s3:*",), ("*",), False, "a")
    deny = iam.Statement("Deny", ("s3:GetObject",), ("*",), False, "d")
    maybe = iam.Statement("Deny", ("s3:GetObject",), ("*",), True, "d")
    assert iam.allowed([allow, deny], "s3:GetObject", "arn:aws:s3:::b/k") is None
    assert iam.allowed([allow, maybe], "s3:GetObject", "arn:aws:s3:::b/k") == allow


def test_eval_gate_and_baseline_gap():
    result = run_eval()
    assert result["gate"]["passed"]
    assert result["diff_only"]["correct"] < result["reviewer"]["correct"]


def test_comment_validation():
    rev = run("shared-role")
    assert narrate.valid(rev, narrate.rules_text(rev))
    assert not narrate.valid(rev, "Looks good, partner-webhook is fine.")
    assert not narrate.valid(rev, "partner-webhook can read data [E99].")
    assert not narrate.valid(rev, "The made-up-billing-service can read data.")


def test_cli_exit_codes(tmp_path, capsys):
    for scenario, code in (("narrow-grant", 0), ("shared-role", 1), ("partial-read", 1)):
        plan, live = samples.generate(scenario)
        (tmp_path / "p.json").write_text(json.dumps(plan))
        (tmp_path / "l.json").write_text(json.dumps(live))
        assert main([str(tmp_path / "p.json"), "--live", str(tmp_path / "l.json")]) == code
    assert main(["eval"]) == 0
