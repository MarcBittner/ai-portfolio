"""The decision: what breaks, what stays open, what a repair costs, when the answer is yes."""

import json

import pytest

from perimeter import sample
from perimeter.repairs import apply_safe, candidates
from perimeter.replay import Acceptance, Scenario, run

EXPORT_REASON = Acceptance(
    caller="arn:aws-us-gov:iam::100000000101:user/svc-data-export",
    actions=["s3:GetObject", "s3:ListBucket"],
    by="On-call lead",
    reason="Unowned long-lived key. It should stop working.",
)


def scenario(**over):
    s = Scenario.load(sample.policy_text(), sample.org_text(), sample.records(), target="ou-production", days=45)
    for k, v in over.items():
        setattr(s, k, v)
    return s


def callers(result, status="refused"):
    return {g.name for g in result.groups if g.status == status}


def test_the_draft_breaks_what_works_today_and_closes_every_theft_path():
    r = run(scenario())
    assert r.go is False
    assert callers(r) == {
        "Records model training",
        "Caseload reporting",
        "Nightly backup copy",
        "Host patching",
        "Monthly restore test",
        "svc-data-export",
    }
    assert [c.name for c in r.theft if c.open] == []
    assert {c.name for c in r.must_work if c.refused} == {
        "Break-glass admin reads a secret from a hotel network",
        "Casework fails over to the recovery region",
    }


def test_calls_that_already_fail_today_are_not_counted_as_breaks():
    r = run(scenario())
    assert r.counts["already_failing"] > 0
    assert "retired-extract" not in callers(r)


def test_silent_failures_come_first():
    r = run(scenario())
    listed = [g for g in r.groups if g.workload]
    silent = [g.on_failure == "silent" for g in listed]
    assert silent == sorted(silent, reverse=True)


def candidate(s, name, kind):
    group = next(g for g in run(s).groups if g.name == name)
    return next(c for c in candidates(s, group) if c.kind == kind)


def test_exempting_a_role_that_lives_on_hosts_reopens_theft():
    c = candidate(scenario(), "Records model training", "exempt-caller")
    assert c.fixes and not c.safe
    assert "Stolen training role keys read records from the internet" in c.opens


def test_exempting_a_role_only_a_service_can_use_opens_nothing():
    c = candidate(scenario(), "Nightly backup copy", "exempt-service-role")
    assert c.fixes and c.safe and c.opens == []


def test_letting_services_act_for_callers_needs_the_front_door_closed_too():
    s = scenario()
    alone = candidate(s, "Caseload reporting", "allow-via-service")
    both = candidate(s, "Caseload reporting", "allow-via-service-close-front-door")
    assert alone.fixes and alone.opens == ["Stolen reporting role keys query records through Athena"]
    assert both.fixes and both.safe


def test_patch_bucket_is_named_instead_of_exempting_the_host_role():
    s = scenario()
    assert candidate(s, "Host patching", "name-resource").safe
    wide = candidate(s, "Host patching", "exempt-caller")
    assert wide.opens == ["A taken-over host copies records to an outside bucket"]


def test_nobody_offers_a_repair_for_a_caller_nobody_owns():
    s = scenario()
    group = next(g for g in run(s).groups if g.name == "svc-data-export")
    assert candidates(s, group) == []


def test_safe_repairs_then_one_signed_refusal_gives_a_yes():
    s = scenario()
    policy, steps, _ = apply_safe(s)
    assert 4 <= len(steps) <= 6
    s = scenario(policy_text=policy)
    r = run(s)
    assert callers(r) == {"svc-data-export"} and not r.go
    assert not any(c.open for c in r.theft) and not any(c.refused for c in r.must_work)
    s.accepted = [EXPORT_REASON]
    r = run(s)
    assert r.go, r.holds
    assert callers(r, "accepted") == {"svc-data-export"}


def test_a_signature_lapses_when_the_rule_refuses_more_than_was_signed():
    s = scenario()
    s.policy_text = apply_safe(s)[0]
    s.accepted = [EXPORT_REASON.model_copy(update={"actions": ["s3:ListBucket"]})]
    r = run(s)
    assert not r.go
    assert "signed" in next(g for g in r.groups if g.name == "svc-data-export").note


def test_a_listed_workload_cannot_be_signed_away():
    s = scenario()
    s.accepted = [
        Acceptance(
            caller="arn:aws-us-gov:iam::100000000101:role/service-role/backup-copy",
            actions=["s3:GetObject", "s3:PutObject", "kms:Decrypt", "kms:GenerateDataKey"],
            by="Someone",
            reason="We will look at it next week.",
        )
    ]
    assert "Nightly backup copy" in callers(run(s))


def test_a_short_window_hides_the_monthly_job_and_says_so():
    s = scenario(days=14)
    s.accepted = [EXPORT_REASON]
    s.policy_text = apply_safe(s)[0]
    r = run(s)
    assert "Monthly restore test" not in callers(r)
    assert [g["name"] for g in r.gaps] == ["Monthly restore test"]
    assert not r.go


def test_the_target_decides_whose_calls_are_judged():
    r = run(scenario(target="ou-sandbox"))
    assert not {"Nightly backup copy", "Host patching"} & callers(r)
    assert r.counts["judged"] < run(scenario()).counts["judged"]


def test_removing_the_rule_breaks_nothing_and_is_still_a_no():
    s = scenario(policy_text='{"Statement":[{"Effect":"Allow","Action":"*","Resource":"*"}]}')
    r = run(s)
    assert callers(r) == set()
    assert all(c.open for c in r.theft)
    assert not r.go


def test_a_call_the_log_cannot_settle_blocks_the_yes():
    text = json.loads(sample.policy_text())
    text["Statement"].append(
        {
            "Sid": "Tagged",
            "Effect": "Deny",
            "Action": "bedrock:InvokeModel",
            "Resource": "*",
            "Condition": {"StringNotEquals": {"aws:Ec2InstanceSourceVpc": "vpc-0prod-west"}},
        }
    )
    r = run(scenario(policy_text=json.dumps(text)))
    unknown = [g for g in r.groups if g.status == "unknown"]
    assert unknown and any("aws:Ec2InstanceSourceVpc" in g.why for g in unknown)
    assert any("cannot tell" in h.lower() for h in r.holds)


def test_the_partition_mistake_is_named():
    assert any("arn:aws:" in h for h in run(scenario()).holds)


def test_an_oversize_policy_is_held():
    text = json.loads(sample.policy_text())
    text["Statement"][0]["Action"] += [f"s3:GetObject{i:04d}" for i in range(700)]
    assert any("10,240" in h for h in run(scenario(policy_text=json.dumps(text))).holds)


def test_an_empty_log_is_never_a_yes():
    s = Scenario.load(sample.policy_text(), sample.org_text(), [], target="ou-production", days=45)
    s.policy_text = apply_safe(s)[0]
    assert run(s).go is False


@pytest.mark.parametrize("target", ["ou-nowhere", ""])
def test_unknown_target_is_an_input_error(target):
    with pytest.raises(ValueError, match="target"):
        run(scenario(target=target))


def test_two_signatures_for_one_caller_add_up():
    s = scenario()
    s.accepted = [
        EXPORT_REASON.model_copy(update={"actions": ["s3:ListBucket"], "by": "Ana"}),
        EXPORT_REASON.model_copy(update={"actions": ["s3:GetObject"], "by": "Ben"}),
    ]
    g = next(g for g in run(s).groups if g.name == "svc-data-export")
    assert g.status == "accepted" and "Ana" in g.note and "Ben" in g.note


def test_the_steps_name_everything_they_repair():
    _, steps, finished = apply_safe(scenario())
    named = " ".join(step["for"] for step in steps)
    assert finished
    for name in ("Records model training", "Caseload reporting", "Casework fails over to the recovery region"):
        assert name in named


def test_running_out_of_time_is_said_and_not_shown_as_nothing_left():
    policy, steps, finished = apply_safe(scenario(), seconds=0)
    assert (policy, steps, finished) == (sample.policy_text(), [], False)


def test_a_repair_that_only_turns_a_refusal_into_cannot_tell_is_not_a_repair(monkeypatch):
    text = json.loads(sample.policy_text())
    text["Statement"] = [text["Statement"][0]]
    text["Statement"][0]["Condition"] = {
        "StringNotEqualsIfExists": {"aws:SourceVpc": ["vpc-0prod-west"]},
        "StringNotEquals": {"aws:PrincipalTag/perimeter": "exempt"},
    }
    s = scenario(policy_text=json.dumps(text))
    before = run(s)
    group = next(g for g in before.groups if g.name == "Nightly backup copy")

    def to_unknown(policy, _):
        policy["Statement"][0]["Condition"]["StringNotEquals"] = {"aws:Ec2InstanceSourceVpc": "vpc-1"}

    monkeypatch.setattr("perimeter.repairs._ideas", lambda *_: iter([("edit", "x", "y", to_unknown)]))
    assert candidates(s, group, before) == []


def test_a_broken_case_in_the_map_is_named():
    org = json.loads(sample.org_text())
    org["must_not_work"][0]["records"] = [{"x": 1}]
    s = Scenario.load(sample.policy_text(), json.dumps(org), sample.records(), target="ou-production", days=45)
    with pytest.raises(ValueError, match="Case .Stolen training role keys"):
        run(s)
