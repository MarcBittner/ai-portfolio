"""The two sample plans are real `terraform show -json` output of the folders in terraform/."""

import copy
import json
from pathlib import Path

import pytest

from auditpath.engine import Settings, trace
from auditpath.facts import PlanError, extract

SAMPLES = Path(__file__).resolve().parents[1] / "src/auditpath/sample"
LEAKY = json.loads((SAMPLES / "leaky.tfplan.json").read_text())
HARDENED = json.loads((SAMPLES / "hardened.tfplan.json").read_text())


def cells(result):
    return {r["id"]: {k: c["status"] for k, c in r["cells"].items()} for r in result["rows"]}


def fails(result, row):
    return {k for k, v in cells(result)[row].items() if v != "pass"}


def moves(result, row):
    return {m["action"]: m["allowed"] for m in next(r for r in result["rows"] if r["id"] == row)["moves"]}


def test_leaky_plan_matches_the_hand_trace():
    r = trace(extract(LEAKY), Settings())
    assert fails(r, "management") == {"locked", "retained", "tamper", "proof"}
    assert fails(r, "s3-data") == {"recorded", "locked", "retained", "tamper", "proof"}
    assert fails(r, "eks:prod") == {"recorded", "locked", "retained", "tamper", "proof"}
    assert fails(r, "app:/app/records-api/audit") == {"complete", "locked", "retained", "tamper", "proof"}
    assert r["verdict"]["ready"] is False


def test_admin_cannot_stop_the_trail_but_can_still_gut_it():
    m = moves(trace(extract(LEAKY), Settings()), "management")
    assert m["cloudtrail:StopLogging"] is False  # the guard SCP
    assert m["cloudtrail:PutEventSelectors"] is True  # not covered by it
    assert m["s3:DeleteObjectVersion + s3:BypassGovernanceRetention"] is True
    assert m["kms:ScheduleKeyDeletion"] is False  # key lives in the archive account


def test_hardened_plan_is_clean_even_for_the_account_root():
    facts = extract(HARDENED)
    for principal in ("platform-admin", "account-root"):
        r = trace(facts, Settings(principal=principal))
        assert [fails(r, row["id"]) for row in r["rows"]] == [set()] * 4, principal
        assert r["verdict"]["ready"] is True


def test_required_retention_changes_the_answer():
    r = trace(extract(LEAKY), Settings(required_days=365))
    assert cells(r)["management"]["retained"] == "pass"
    assert cells(r)["eks:prod"]["retained"] == "fail"  # lifecycle removes objects at 90 days


def test_every_fix_together_closes_every_gap_and_undo_reopens():
    facts = extract(LEAKY)
    plan = trace(facts, Settings())["backlog"]
    all_ids = [i["id"] for i in plan]
    done = trace(facts, Settings(applied=all_ids))
    assert done["verdict"]["ready"] is True, cells(done)
    without = trace(facts, Settings(applied=[i for i in all_ids if i != "compliance-lock"]))
    assert cells(without)["management"]["locked"] == "fail"


def test_fix_is_not_counted_before_the_fix_it_depends_on():
    r = trace(extract(LEAKY), Settings(applied=["compliance-lock"]))
    assert r["ignored"] == ["compliance-lock"]


def test_backlog_puts_unrecoverable_loss_first_and_respects_capacity():
    small = trace(extract(LEAKY), Settings(capacity=2, window_day=74))["backlog"]
    assert [i["id"] for i in small[:2]] == ["eks-audit-logs", "keep-every-event"]
    assert small[0]["sprint"] == 1 and small[0]["cost_of_waiting"].startswith("88 days")
    large = trace(extract(LEAKY), Settings(capacity=20))["backlog"]
    assert {i["sprint"] for i in large} == {1}
    assert max(i["sprint"] for i in small) > 3
    order = [i["id"] for i in small]
    for item in small:
        assert all(order.index(d) < order.index(item["id"]) for d in item["needs"])


def edit(plan, address, **values):
    plan = copy.deepcopy(plan)
    for res in plan["planned_values"]["root_module"]["resources"]:
        if res["address"] == address:
            res["values"].update(values)
    return plan


def test_unknown_bucket_policy_is_never_a_pass():
    plan = edit(HARDENED, "aws_s3_bucket_policy.audit", policy=None)
    r = trace(extract(plan), Settings())
    assert cells(r)["management"]["tamper"] == "unverified"
    assert r["verdict"]["ready"] is False


def test_unattached_scp_protects_nothing():
    plan = copy.deepcopy(HARDENED)
    root = plan["planned_values"]["root_module"]
    root["resources"] = [x for x in root["resources"] if x["type"] != "aws_organizations_policy_attachment"]
    r = trace(extract(plan), Settings())
    assert cells(r)["management"]["tamper"] == "fail"
    assert any("not attached" in n for n in r["notes"])


def test_resources_inside_a_module_are_linked():
    plan = {"format_version": "1.2", "planned_values": {"root_module": {"child_modules": [{
        "address": "module.logs",
        "resources": [
            {"address": "module.logs.aws_s3_bucket.a", "type": "aws_s3_bucket", "name": "a",
             "values": {"bucket": "mod-bucket"}},
            {"address": "module.logs.aws_cloudtrail.t", "type": "aws_cloudtrail", "name": "t",
             "values": {"name": "t"}}]}]}},
        "configuration": {"root_module": {"module_calls": {"logs": {"module": {"resources": [
            {"address": "aws_cloudtrail.t", "provider_config_key": "aws",
             "expressions": {"s3_bucket_name": {"references": ["aws_s3_bucket.a.id", "aws_s3_bucket.a"]}}}
        ]}}}}}}
    r = trace(extract(plan), Settings())
    assert cells(r)["management"]["delivered"] == "pass"


@pytest.mark.parametrize("junk", [
    None, [], {}, {"planned_values": 3}, {"planned_values": {"root_module": {}}},
    {"planned_values": {"root_module": {"resources": [1]}}},
])
def test_bad_input_is_refused_with_a_reason(junk):
    with pytest.raises(PlanError):
        extract(junk)


def test_taking_over_the_role_an_scp_exempts_is_a_way_round_it():
    plan = copy.deepcopy(HARDENED)
    for res in plan["planned_values"]["root_module"]["resources"]:
        if res["type"] == "aws_organizations_policy":
            doc = json.loads(res["values"]["content"])
            doc["Statement"] = [s for s in doc["Statement"] if s["Sid"] != "ProtectExemptRole"]
            res["values"]["content"] = json.dumps(doc)
    r = trace(extract(plan), Settings(principal="account-root"))
    assert moves(r, "management")["iam:UpdateAssumeRolePolicy"] is True
    assert cells(r)["management"]["tamper"] == "fail"


def test_no_trail_is_not_tamper_proof():
    plan = copy.deepcopy(HARDENED)
    root = plan["planned_values"]["root_module"]
    root["resources"] = [x for x in root["resources"] if x["type"] != "aws_cloudtrail"]
    r = trace(extract(plan), Settings())
    assert set(cells(r)["management"].values()) == {"fail"}


def test_a_provider_alias_that_only_changes_region_is_not_an_account_boundary():
    plan = copy.deepcopy(LEAKY)
    del plan["configuration"]["provider_config"]["aws.log_archive"]["expressions"]["profile"]
    facts = extract(plan)
    assert {b.account for b in facts.buckets.values()} == {"aws"}
    assert any("aws.log_archive" in n for n in facts.notes)


def test_without_a_workload_account_id_a_grant_to_an_account_is_unverified():
    plan = copy.deepcopy(LEAKY)
    for res in plan["planned_values"]["root_module"]["resources"]:
        values = res["values"]
        values.pop("role_arn", None)
        values.pop("target_id", None)
        values.pop("assume_role_policy", None)
        for block in values.get("extended_s3_configuration") or []:
            block.pop("role_arn", None)
    facts = extract(plan)
    assert facts.buckets["aws_s3_bucket.audit"].policy is None


def test_oversized_plans_are_refused():
    plan = copy.deepcopy(HARDENED)
    plan["planned_values"]["root_module"]["resources"] *= 200
    with pytest.raises(PlanError):
        extract(plan)


def test_the_attack_counts_in_the_readme():
    facts = extract(LEAKY)
    plan = trace(facts, Settings())["backlog"]
    first = [i["id"] for i in plan if i["sprint"] == 1]
    for applied, expected in (([], (27, 33)), (first, (15, 33)), ([i["id"] for i in plan], (0, 37))):
        tried = [m for row in trace(facts, Settings(applied=applied))["rows"] for m in row["moves"]]
        assert (sum(m["allowed"] for m in tried), len(tried)) == expected
