"""The sample incident, worked out by hand on paper first."""
import json
import time

import pytest

from lockout import planner, sample, sim

DRAFT = sample.DRAFT
ALL_ROWS = {
    "user:ci-deploy", "user:nightly-report", "role:release-deployer", "role:support-access", "role:web-host",
    "host:web-03", "secret:prod/orders-db", "secret:prod/github-bot", "secret:prod/azure-backup",
    "secret:prod/gcp-routes", "github:parcel-works/shop", "azure:backup-writer",
    "gcp:route-planner@parcel-routes.iam.gserviceaccount.com"}
SA = "gcp:route-planner@parcel-routes.iam.gserviceaccount.com"


def case(**change):
    docs = {k: json.loads(v) for k, v in sample.documents().items()}
    for name, edit in change.items():
        edit(docs[name])
    return sim.load({k: json.dumps(v) for k, v in docs.items()})


def held(report, step=-1):
    return {r["id"] for r in report["rows"] if r["cells"][step]["held"]}


def test_the_leaked_key_reaches_everything_before_any_step():
    report = sim.run(case(), [])
    assert held(report, 0) == ALL_ROWS
    assert {r["id"] for r in report["rows"] if r["seen"]} == {
        "user:ci-deploy", "role:release-deployer", "secret:prod/azure-backup", "secret:prod/github-bot",
        "user:nightly-report", "role:support-access", "host:web-03"}


def test_the_usual_order_locks_nobody_out():
    report = sim.run(case(), DRAFT)
    # The attacker reads each new secret value, makes a new key for ci-deploy, and keeps the open shell.
    assert held(report) == ALL_ROWS
    assert not report["locked_out"]
    early = {s["id"] for s in report["steps"] if s["undone"]}
    assert {"rotate:prod/github-bot", "rotate:prod/azure-backup", "keysoff:ci-deploy", "isolate:web-03"} <= early


def test_turning_off_a_key_does_not_end_the_role_session():
    def no_powers(iam):
        iam["RoleDetailList"][0]["RolePolicyList"][0]["PolicyDocument"]["Statement"].pop()
    report = sim.run(case(iam=no_powers), ["keysoff:ci-deploy"])
    now = held(report)
    assert "user:ci-deploy" not in now and "role:release-deployer" in now


def test_revoking_sessions_fails_while_an_entrance_is_open():
    assert "role:release-deployer" in held(sim.run(case(), ["revoke:release-deployer"]))
    assert "role:release-deployer" not in held(sim.run(case(), ["deny:release-deployer"]))


def test_secret_rotated_last_stays_secret_but_first_does_not():
    cut = ["deny:release-deployer", "untrust:support-access:999988887777", "revoke:support-access"]
    assert "secret:prod/github-bot" in held(sim.run(case(), ["rotate:prod/github-bot", *cut]))
    assert "secret:prod/github-bot" not in held(sim.run(case(), [*cut, "rotate:prod/github-bot"]))


def test_cloud_tokens_outlive_the_rotated_secret():
    cut = ["deny:release-deployer", "untrust:support-access:999988887777", "revoke:support-access"]
    rotated = [*cut, "rotate:prod/azure-backup", "rotate:prod/gcp-routes"]
    assert {"azure:backup-writer", SA} <= held(sim.run(case(), rotated))
    hour = held(sim.run(case(), [*rotated, "wait:60"]))
    assert "azure:backup-writer" in hour and SA not in hour
    assert "azure:backup-writer" not in held(sim.run(case(), [*rotated, "wait:90"]))
    assert "azure:backup-writer" not in held(sim.run(case(), [*rotated, "unassign:backup-writer"]))
    assert SA not in held(sim.run(case(), [*rotated, "disable:" + SA[4:]]))


def test_removing_a_trust_leaves_its_open_session():
    cut = ["deny:release-deployer", "untrust:support-access:999988887777"]
    assert "role:support-access" in held(sim.run(case(), cut))
    assert "role:support-access" not in held(sim.run(case(), [*cut, "revoke:support-access"]))


def test_security_group_swap_leaves_the_open_shell():
    cut = ["deny:release-deployer"]
    assert "host:web-03" in held(sim.run(case(), [*cut, "isolate:web-03"]))
    assert "host:web-03" not in held(sim.run(case(), [*cut, "cut:web-03"]))
    assert "host:web-03" not in held(sim.run(case(), [*cut, "stop:web-03"]))


@pytest.mark.parametrize("plan,state", [
    (["stop:web-03", "capture:web-03"], "lost"), (["isolate:web-03", "capture:web-03"], "lost"),
    (["capture:web-03", "stop:web-03"], "kept"), ([], "open")])
def test_memory_must_be_captured_first(plan, state):
    assert sim.run(case(), plan)["evidence"] == [{"host": "web-03", "state": state}]


def test_removed_trust_comes_back_while_the_attacker_can_edit_trusts():
    assert "role:support-access" in held(sim.run(case(), ["untrust:support-access:999988887777", "revoke:support-access"]))


def test_admin_elsewhere_can_lift_a_deny():
    def admin(iam):
        iam["RoleDetailList"][1]["RolePolicyList"][0]["PolicyDocument"]["Statement"].append(
            {"Effect": "Allow", "Action": "iam:*", "Resource": "*"})
    assert "role:release-deployer" in held(sim.run(case(iam=admin), ["deny:release-deployer"]))


def test_proposed_plan_locks_out_and_no_cutting_step_can_go():
    c = case()
    plan = planner.propose(c, [])["plan"]
    report = sim.run(c, plan)
    assert report["steps"][2]["label"] == "Deny everything to release-deployer"
    assert (report["locked_at"], len(plan)) == ("14:28", 14)
    assert report["locked_out"] and report["evidence"][0]["state"] == "kept"
    for step in plan:
        if not step.startswith("capture:"):
            assert not sim.run(c, [s for s in plan if s != step])["locked_out"], step


def test_a_step_finished_later_says_which_step_finishes_it():
    plan = ["deny:release-deployer", "untrust:support-access:999988887777", "revoke:support-access"]
    steps = sim.run(case(), plan)["steps"]
    assert steps[1]["undone"] and steps[1]["closed_by"] == 3
    assert not steps[2]["undone"]


def test_keeping_a_service_changes_the_plan_or_says_why_not():
    c = case()
    plain = planner.propose(c, [])["plan"]
    kept = planner.propose(c, ["Backups to Azure"])["plan"]
    assert "unassign:backup-writer" in plain and "unassign:backup-writer" not in kept
    assert kept[-1] == "wait:90" and sim.run(c, kept)["locked_out"]
    none = planner.propose(c, ["Releases"])
    assert none["plan"] is None and "release" in none["why"].lower()


def test_backwards_plan_fails():
    c = case()
    plan = planner.propose(c, [])["plan"]
    assert not sim.run(c, plan[::-1])["locked_out"]


def test_unknown_step_is_refused():
    with pytest.raises(sim.InputError):
        sim.run(case(), ["rotate:nothing"])


def test_a_quiet_trail_still_starts_from_the_leaked_key():
    report = sim.run(case(trail=lambda t: t["Records"].clear()), [])
    assert {"user:ci-deploy", "role:release-deployer", "secret:prod/gcp-routes"} <= held(report)
    assert "role:support-access" in held(report)


@pytest.mark.parametrize("docs,says", [
    ({"iam": "{"}, "line 1"), ({"iam": "[]"}, "object"), ({"estate": "{}"}, "leaked_key"),
    ({"trail": '{"Records": 3}'}, "Records")])
def test_broken_documents_are_named(docs, says):
    with pytest.raises(sim.InputError, match=says):
        sim.load({**sample.documents(), **docs})


def test_a_large_export_gets_an_answer_in_time(monkeypatch):
    def grow(iam):
        for i in range(60):
            role = json.loads(json.dumps(iam["RoleDetailList"][0]))
            role |= {"RoleName": f"copy-{i}", "Arn": f"{role['Arn']}-{i}"}
            iam["RoleDetailList"].append(role)

    monkeypatch.setattr(planner, "SECONDS", 0.5)
    begun = time.monotonic()
    c = case(iam=grow)
    assert sim.run(c, [])["ways"] == len(ALL_ROWS) + 60
    try:
        planner.propose(c, [])
    except sim.InputError as e:
        assert "too large" in str(e)
    assert time.monotonic() - begun < 5


def make_admin(iam):
    iam["UserDetailList"][0]["AttachedManagedPolicies"] = [
        {"PolicyName": "AdministratorAccess", "PolicyArn": "arn:aws:iam::aws:policy/AdministratorAccess"}]


def test_an_admin_key_needs_a_deny_on_the_user_first():
    c = case(iam=make_admin)
    # The role makes a new key for the user, and the user lifts the deny on the role: neither order works.
    assert not sim.run(c, ["keysoff:ci-deploy", "deny:release-deployer", "keysoff:ci-deploy"])["locked_out"]
    now = held(sim.run(c, ["denyuser:ci-deploy", "deny:release-deployer"]))
    assert not {"user:ci-deploy", "role:release-deployer"} & now
    plan = planner.propose(c, [])["plan"]
    assert "denyuser:ci-deploy" in plan and sim.run(c, plan)["locked_out"]


def test_a_denied_user_comes_back_when_another_admin_lifts_it():
    def admin(iam):
        iam["RoleDetailList"][0]["RolePolicyList"][0]["PolicyDocument"]["Statement"].append(
            {"Effect": "Allow", "Action": "iam:*", "Resource": "*"})
    assert "user:ci-deploy" in held(sim.run(case(iam=admin), ["denyuser:ci-deploy"]))
    assert "user:ci-deploy" not in held(sim.run(case(), ["denyuser:ci-deploy"]))
