"""What real exports contain and the sample does not. Each case here once gave a false all-clear or a wrong command."""
import json

import pytest
from fastapi.testclient import TestClient

from lockout import iam, planner, sample, sim
from lockout.main import app

from .test_sim import case, held

ROOT = "arn:aws:iam::{}:root"


def test_two_parties_leave_one_trust_and_stay_out():
    def two(d):
        d["RoleDetailList"][1]["AssumeRolePolicyDocument"]["Statement"][0]["Principal"]["AWS"].append(ROOT.format("999900001111"))
    steps = sim.run(case(iam=two), ["untrust:support-access:999988887777", "untrust:support-access:999900001111"])["steps"]
    assert "999988887777" not in steps[1]["commands"][0] and "444455556666" in steps[1]["commands"][0]


def test_a_trust_that_loses_its_last_party_is_still_a_valid_policy():
    trust = {"Version": "2012-10-17", "Statement": [{"Effect": "Allow", "Principal": {"AWS": ROOT.format("999988887777")},
                                                    "Action": "sts:AssumeRole"}]}
    left = sim.without(trust, "999988887777")
    assert left["Statement"] and not iam.trust_allows(left)


def test_a_key_is_turned_off_together_with_the_sessions_it_opened():
    first, second = sim.run(case(), ["keysoff:nightly-report"])["steps"][0]["commands"]
    assert "update-access-key" in first and "aws:TokenIssueTime" in second and "put-user-policy" in second


def test_each_secret_has_its_own_file():
    steps = sim.run(case(), ["rotate:prod/azure-backup", "rotate:prod/github-bot"])["steps"]
    files = [{w for w in " ".join(s["commands"]).replace("file://", " ").split() if w.startswith("new-")} for s in steps]
    assert len(files[0]) == len(files[1]) == 1 and not files[0] & files[1]
    assert "{new}" not in str(steps)


@pytest.mark.parametrize("resource", [
    "arn:aws:secretsmanager:us-east-1:111122223333:secret:prod/a-*",
    "arn:aws:secretsmanager:us-east-1:111122223333:secret:prod/a-x1Y2z3"])
def test_an_allow_in_another_region_or_with_a_full_arn_counts(resource):
    asked = "arn:aws:secretsmanager:any-region:111122223333:secret:prod/a-AbCdEf"
    allow = [{"Effect": "Allow", "Action": "*", "Resource": resource}]
    assert iam.allows(allow, "secretsmanager:GetSecretValue", asked)
    everything = {"Effect": "Allow", "Action": "*", "Resource": "*"}
    assert iam.allows([everything, {"Effect": "Deny", "Action": "*", "Resource": resource}], "secretsmanager:GetSecretValue", asked)


def test_the_date_format_of_cloudtrail_is_read():
    def real(t):
        t["Records"][2]["responseElements"]["credentials"]["expiration"] = "Jun 12, 2026, 3:05:30 PM"
    assert len(held(sim.run(case(trail=real), []), 0)) == 13


def record(name, **more):
    return {"eventTime": "2026-06-12T13:50:00Z", "eventName": name, "userIdentity": {"accessKeyId": "ASIAEXAMPLEDEPLOYER1"}, **more}


@pytest.mark.parametrize("extra,warns", [
    (record("CreateUser", requestParameters={"userName": "backdoor"}), "CreateUser"),
    (record("AssumeRole", requestParameters={"roleArn": "arn:aws:iam::444455556666:role/web-host"}), "444455556666:role/web-host"),
    (record("GetSecretValue", requestParameters={"secretId": "prod/other"}), "prod/other"),
    (record("DescribeInstances"), "")])
def test_a_call_the_page_cannot_follow_is_named(extra, warns):
    warnings = " ".join(case(trail=lambda t: t["Records"].append(extra)).warnings)
    assert warns in warnings and bool(warnings) == bool(warns)


def test_a_session_token_of_the_key_is_followed():
    def token(t):
        t["Records"] = [record("GetSessionToken", userIdentity={"accessKeyId": "AKIAEXAMPLECIDEPLOY1"},
                               responseElements={"credentials": {"accessKeyId": "ASIATOKEN"}}),
                        record("GetSecretValue", eventTime="2026-06-12T13:51:00Z", userIdentity={"accessKeyId": "ASIATOKEN"},
                               requestParameters={"secretId": "prod/orders-db"})]
    assert "secret:prod/orders-db" in case(trail=token).seen


def ec2(d):
    d["RoleDetailList"][0]["RolePolicyList"][0]["PolicyDocument"]["Statement"].append(
        {"Effect": "Allow", "Action": "ec2:*", "Resource": "*"})


def test_an_attacker_with_ec2_rights_starts_the_server_again():
    c = case(iam=ec2)
    for step in ("stop", "cut"):
        assert "host:web-03" in held(sim.run(c, [f"{step}:web-03"]))
        assert "host:web-03" not in held(sim.run(c, ["deny:release-deployer", f"{step}:web-03"]))
    plan = planner.propose(c, [])["plan"]
    assert plan and sim.run(c, plan)["locked_out"]


def test_put_policy_overwrites_a_deny():
    def put(d):
        d["RoleDetailList"][1]["RolePolicyList"][0]["PolicyDocument"]["Statement"].append(
            {"Effect": "Allow", "Action": "iam:PutRolePolicy", "Resource": "*"})
    c = case(iam=put)
    assert "role:release-deployer" in held(sim.run(c, ["deny:release-deployer"]))
    assert "support-access may use iam:PutRolePolicy" in " ".join(sim.run(c, [])["warnings"])


def test_the_gate_reads_users_too_and_asks_for_the_records_since():
    def admin(d):
        policy = d["UserDetailList"][1]["UserPolicyList"][0]["PolicyDocument"]
        policy["Statement"] = [{"Effect": "Allow", "Action": "*", "Resource": "*"}]
    gate = {g["title"]: g for g in sim.run(case(iam=admin), [])["gate"]}
    assert "nightly-report may use iam:CreateAccessKey" in gate["No identity can hand out access or read each secret"]["detail"]
    assert not gate["CloudTrail records since 14:00 are checked"]["ok"]


@pytest.mark.parametrize("name,path,value", [
    ("trail", ["Records", 0, "userIdentity", "accessKeyId"], ["x"]), ("iam", ["UserDetailList", 0, "GroupList"], [{"a": 1}]),
    ("iam", ["RoleDetailList", 0, "AssumeRolePolicyDocument", "Statement", 1, "Condition"], ["x"]),
    ("iam", ["RoleDetailList", 0, "AssumeRolePolicyDocument", "Statement", 0, "Principal"], 5),
    ("estate", ["hosts", 0, "role"], "\ud800"), ("estate", ["services", 0, "needs"], [{}]), ("estate", ["now"], "0001-01-01T00:00:00Z"),
    ("estate", ["now"], "9999-12-31T23:59:00Z"), ("estate", ["hosts", 0, "name"], "\ud800"),
    ("iam", ["UserDetailList", 0, "Arn"], "x"), ("iam", ["AccessKeys", 0, "UserName"], "nobody"),
    ("trail", ["Records", 2, "responseElements", "credentials", "expiration"], "soon")])
def test_odd_values_never_end_in_a_server_error(name, path, value):
    docs = {k: json.loads(v) for k, v in sample.documents().items()}
    at = docs[name]
    for p in path[:-1]:
        at = at[p]
    at[path[-1]] = value
    docs = {k: json.dumps(v) for k, v in docs.items()}
    client = TestClient(app, raise_server_exceptions=False)
    for url, body in (("/api/check", {"plan": ["wait:90"]}), ("/api/plan", {"keep": []})):
        assert client.post(url, json={"documents": docs} | body).status_code in (200, 422)
