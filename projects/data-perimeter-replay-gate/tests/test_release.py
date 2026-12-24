import asyncio
import json

import hcl2
import pytest
from fastapi.testclient import TestClient

from perimeter import main as main_module
from perimeter import sample
from perimeter.__main__ import main
from perimeter.main import app
from perimeter.policy import PolicyError
from perimeter.release import policy_from

client = TestClient(app)
SIGNED = [
    {
        "caller": "arn:aws-us-gov:iam::100000000101:user/svc-data-export",
        "actions": ["s3:GetObject", "s3:ListBucket"],
        "by": "On-call lead",
        "reason": "Unowned long-lived key. It should stop working.",
    }
]


def ask(**over):
    return {"policy": sample.policy_text(), **over}


def fixed_policy():
    return client.post("/api/apply-safe", json=ask()).json()["policy"]


def test_no_terraform_while_on_hold():
    r = client.post("/api/terraform", json=ask())
    assert r.status_code == 409 and "refused" in r.json()["detail"]
    assert "do not attach" in client.post("/api/record", json=ask()).text


def test_a_yes_gives_terraform_that_holds_the_same_policy():
    policy = fixed_policy()
    body = ask(policy=policy, accepted=SIGNED)
    assert client.post("/api/replay", json=body).json()["go"] is True
    text = client.post("/api/terraform", json=body).text
    parsed = hcl2.loads(text)
    kinds = [k.strip('"') for r in parsed["resource"] for k in r]
    assert kinds == ["aws_organizations_policy", "aws_organizations_policy_attachment"]
    for value in ("vpc-0recovery-east", "aws:ViaAWSService", "ou-production", "athena:GetQueryResults"):
        assert value in text
    record = client.post("/api/record", json=body).text
    assert "may be attached" in record and "On-call lead" in record and "svc-data-export" in record


def test_policy_variables_are_escaped_for_terraform():
    doc = json.loads(fixed_policy())
    doc["Statement"].append(
        {"Sid": "Own", "Effect": "Deny", "Action": "fsx:X", "Resource": "arn:aws-us-gov:s3:::${aws:PrincipalAccount}/*"}
    )
    body = ask(policy=json.dumps(doc), accepted=SIGNED)
    assert "$${aws:PrincipalAccount}" in client.post("/api/terraform", json=body).text


def plan(*changes):
    return json.dumps({"format_version": "1.2", "resource_changes": list(changes)})


def change(name, content):
    after = {"name": name, "type": "SERVICE_CONTROL_POLICY", "content": content}
    return {"address": f"p.{name}", "type": "aws_organizations_policy", "change": {"actions": ["create"], "after": after}}


def test_a_terraform_plan_names_its_policy_and_target():
    attach = {
        "address": "a.x",
        "type": "aws_organizations_policy_attachment",
        "change": {"actions": ["create"], "after": {"target_id": "ou-staging"}},
    }
    got = policy_from(plan(change("edge", sample.policy_text()), attach))
    assert (got["name"], got["target"]) == ("edge", "ou-staging")
    assert json.loads(got["policy"]) == json.loads(sample.policy_text())


@pytest.mark.parametrize(
    "text, message",
    [
        (plan(), "none"),
        (plan(change("a", "{}"), change("b", "{}")), "p.a, p.b"),
        (plan(change("a", None)), "does not know"),
        (plan(change("a", "{}")), "Statement"),
        (json.dumps({"resource_changes": [None, 3, {"change": None}]}), "none"),
    ],
)
def test_plans_that_cannot_be_judged(text, message):
    with pytest.raises(PolicyError, match=message):
        policy_from(text)


@pytest.mark.parametrize(
    "over, message",
    [
        ({"policy": "{"}, "line 1"),
        ({"log": "[1]"}, "Log record 1"),
        ({"log": '{"Records": 3}'}, "Records"),
        ({"log": '[{"eventTime":"yesterday","eventSource":"a","eventName":"b","userIdentity":{"type":"Root"}}]'}, "date"),
        ({"org": "{}"}, "organization map"),
        ({"target": "ou-none"}, "ou-none"),
        ({"days": 0}, "days"),
        ({"accepted": [{**SIGNED[0], "reason": "ok"}]}, "reason"),
    ],
)
def test_bad_input_is_a_sentence_not_a_crash(over, message):
    r = client.post("/api/replay", json=ask(**over))
    assert r.status_code == 422 and message in r.json()["detail"]


def test_a_log_that_is_too_large_is_refused():
    r = client.post("/api/replay", content=b"x", headers={"content-length": "7000000"})
    assert r.status_code == 413


def test_own_log_and_map_are_used_and_nothing_is_kept():
    own = [r for r in sample.records() if "svc-data-export" in r["userIdentity"].get("arn", "")]
    mine = client.post("/api/replay", json=ask(log=json.dumps({"Records": own}))).json()
    assert {g["name"] for g in mine["groups"]} == {"svc-data-export"} and mine["gaps"]
    assert len(client.post("/api/replay", json=ask()).json()["groups"]) == 6


def test_repairs_for_something_already_fixed_are_a_conflict():
    first = client.post("/api/replay", json=ask()).json()["groups"][0]
    body = ask(kind="caller", id=first["id"])
    assert client.post("/api/repairs", json=body).json()[0]["safe"]
    assert client.post("/api/repairs", json={**body, "policy": fixed_policy()}).status_code == 409


def test_command_line_exit_codes(tmp_path, capsys):
    files = {"policy.json": sample.policy_text(), "log.json": sample.records_text(), "org.json": sample.org_text()}
    for name, text in files.items():
        (tmp_path / name).write_text(text)
    args = [str(tmp_path / "policy.json"), "--log", str(tmp_path / "log.json"), "--org", str(tmp_path / "org.json")]
    assert main([*args, "--target", "ou-production"]) == 1
    assert "Nightly backup copy" in capsys.readouterr().out
    assert main([*args, "--target", "ou-none"]) == 2
    (tmp_path / "policy.json").write_text(client.post("/api/apply-safe", json=ask(target="ou-sandbox")).json()["policy"])
    assert main([*args, "--target", "ou-sandbox"]) == 0


def test_the_record_never_claims_more_than_the_replay_showed():
    text = client.post("/api/record", json=ask(policy='{"Statement":{"Effect":"Allow","Action":"*","Resource":"*"}}')).text
    assert "0 of 5 listed theft cases are refused" in text and "do not attach" in text


def test_broken_records_are_refused_never_a_crash():
    good = sample.records()[5]
    junk = [None, 7, "x", [], ["a"], {}, {"a": 1}, True]
    spots = [*good, "vpcEndpointId", "errorCode", "tlsDetails"]
    for spot in spots:
        for value in junk:
            log = json.dumps([{**good, spot: value}])
            assert client.post("/api/replay", json=ask(log=log)).status_code in (200, 422), (spot, value)
    for spot in ("type", "accountId", "arn", "accessKeyId", "sessionContext", "invokedBy"):
        for value in junk:
            log = json.dumps([{**good, "userIdentity": {**good["userIdentity"], spot: value}}])
            assert client.post("/api/replay", json=ask(log=log)).status_code in (200, 422), (spot, value)
    for value in junk:
        for item in ({"ARN": value}, {"accountId": value, "ARN": "x"}, {"type": value, "ARN": "a:b"}, value):
            log = json.dumps([{**good, "resources": [item]}])
            assert client.post("/api/replay", json=ask(log=log)).status_code in (200, 422), item


def test_large_logs_take_turns_and_small_requests_do_not_wait(monkeypatch):
    monkeypatch.setattr("perimeter.main.WAIT_SECONDS", 0.05)
    monkeypatch.setattr("perimeter.main._large", asyncio.Lock())
    big = ask(log=sample.records_text())
    asyncio.run(main_module._large.acquire())
    assert client.post("/api/replay", json=big).status_code == 429
    assert client.post("/api/replay", json=ask()).status_code == 200
    main_module._large.release()
    assert client.post("/api/replay", json=big).status_code == 200
    assert client.post("/api/replay", json={**big, "days": 0}).status_code == 422
    assert client.post("/api/replay", json=big).status_code == 200
