"""Plans that look fine and are not. Each of these once came out as a pass or as no advice."""

import copy
import json

from test_trace import HARDENED, LEAKY, cells, edit

from auditpath import record
from auditpath.engine import Settings, trace
from auditpath.facts import extract
from auditpath.iam import Actor, Target, decide, statements

SELECTOR = {"read_write_type": "All", "include_management_events": True, "data_resource": [
    {"type": "AWS::S3::Object", "values": ["arn:aws:s3:::example-patient-documents/"]}]}


def without(plan, *addresses):
    plan = copy.deepcopy(plan)
    root = plan["planned_values"]["root_module"]
    root["resources"] = [r for r in root["resources"] if r["address"] not in addresses]
    return plan


def management(**trail_values):
    r = trace(extract(edit(HARDENED, "aws_cloudtrail.main", **trail_values)), Settings())
    return cells(r)["management"]


def test_a_trail_that_leaves_out_management_events_does_not_pass():
    assert management(event_selector=[{**SELECTOR, "include_management_events": False}])["recorded"] == "fail"
    data_only = {"field_selector": [{"field": "eventCategory", "equals": ["Data"]},
                                    {"field": "resources.type", "equals": ["AWS::S3::Object"]}]}
    assert management(event_selector=[], advanced_event_selector=[data_only])["recorded"] == "fail"
    every = {"field_selector": [{"field": "eventCategory", "equals": ["Management"]}]}
    both = management(event_selector=[], advanced_event_selector=[data_only, every])
    assert set(both.values()) == {"pass"}


def test_a_trail_that_keeps_some_management_events_is_not_complete():
    assert management(event_selector=[{**SELECTOR, "read_write_type": "WriteOnly"}])["complete"] == "fail"
    kms = {**SELECTOR, "exclude_management_event_sources": ["kms.amazonaws.com"]}
    assert management(event_selector=[kms])["complete"] == "fail"
    halves = [{**SELECTOR, "read_write_type": t} for t in ("ReadOnly", "WriteOnly")]
    assert management(event_selector=halves)["complete"] == "pass"


def test_an_scp_on_another_account_protects_nothing_here():
    plan = edit(HARDENED, "aws_organizations_policy_attachment.guard_trail", target_id="222222222222")
    r = trace(extract(plan), Settings())
    assert cells(r)["management"]["tamper"] == "fail"
    assert any("222222222222" in n for n in r["notes"])


def test_an_scp_on_an_ou_is_counted_and_the_assumption_is_said():
    plan = edit(HARDENED, "aws_organizations_policy_attachment.guard_trail", target_id="ou-ab12-cdef3456")
    r = trace(extract(plan), Settings())
    assert cells(r)["management"]["tamper"] == "pass"
    assert any("ou-ab12-cdef3456" in n and "assume" in n for n in r["notes"])


def test_an_allow_for_everyone_but_someone_reaches_the_platform_account():
    policy = statements({"Statement": {"Effect": "Allow", "Action": "s3:*", "Resource": "*",
                                       "NotPrincipal": {"AWS": "arn:aws:iam::333333333333:root"}}}, "bucket")
    admin = Actor("arn:aws:iam::111111111111:role/platform-admin", "workload")
    identity = statements({"Statement": {"Effect": "Allow", "Action": "*", "Resource": "*"}}, "role")
    target = Target("arn:aws:s3:::a/x", "archive", policy)
    assert decide("s3:DeleteObject", target, admin, identity, []).allowed


def test_the_backlog_covers_a_narrow_trail_a_missing_trail_and_a_missing_filter():
    plans = [
        edit(HARDENED, "aws_cloudtrail.main", is_multi_region_trail=False),
        edit(HARDENED, "aws_cloudtrail.main", enable_logging=False),
        without(HARDENED, "aws_cloudtrail.main"),
        without(LEAKY, "aws_cloudwatch_log_subscription_filter.app",
                "aws_cloudwatch_log_subscription_filter.eks"),
    ]
    for plan in plans:
        facts = extract(plan)
        items = trace(facts, Settings())["backlog"]
        assert items
        done = trace(facts, Settings(applied=[i["id"] for i in items]))
        assert done["verdict"]["ready"] is True, cells(done)


def test_when_no_change_closes_the_rest_the_verdict_says_so():
    facts = extract(edit(HARDENED, "aws_s3_bucket_policy.audit", policy=None))
    r = trace(facts, Settings())
    r = trace(facts, Settings(applied=[i["id"] for i in r["backlog"]]))
    assert "cannot be checked" in r["verdict"]["headline"]
    assert "No change in the backlog" in r["verdict"]["decision"]


def test_the_backlog_order_is_lost_then_erasable_then_stoppable_then_unprovable():
    kinds = [i["kind"] for i in trace(extract(LEAKY), Settings())["backlog"]]
    rank = ["lost", "destroyable", "stoppable", "unprovable"]
    assert set(kinds) == set(rank)
    assert kinds == sorted(kinds, key=rank.index)


def test_evidence_names_the_resource_of_that_path():
    r = trace(extract(LEAKY), Settings())
    found = {row["id"]: row["cells"] for row in r["rows"]}
    assert "platform-trail" in found["management"]["recorded"]["evidence"]
    assert "--name prod" in found["eks:prod"]["recorded"]["evidence"]
    assert "example-platform-logs" in found["app:/app/records-api/audit"]["locked"]["evidence"]
    text = record.write(r, 2190, 74)
    assert "--name prod" in text and "--bucket example-platform-logs" in text


def test_applied_changes_do_not_promise_older_records():
    facts = extract(LEAKY)
    ids = [i["id"] for i in trace(facts, Settings())["backlog"]]
    assert any("stay lost" in x for x in trace(facts, Settings(applied=ids))["verdict"]["lines"])


def test_a_hostile_name_stays_one_shell_word_in_the_evidence():
    plan = json.loads(json.dumps(LEAKY).replace("platform-trail", "x; rm -rf ~"))
    r = trace(extract(plan), Settings())
    assert "'x; rm -rf ~'" in r["rows"][0]["cells"]["recorded"]["evidence"]
