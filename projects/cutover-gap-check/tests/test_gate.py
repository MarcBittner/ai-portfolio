import copy
import json
import subprocess
import sys

from cfnlint import api
from fastapi.testclient import TestClient

from cutgate.main import app
from cutgate.rules import repair, report
from cutgate.sample import DB_LITERAL, TEMPLATE

client = TestClient(app)


def test_example_is_blocked_for_the_reasons_it_was_built_with():
    found = {(f["resource"], f["area"]) for f in report(TEMPLATE)["findings"] if f["severity"] == "blocker"}
    assert found == {("AppSecurityGroup", "Network"), ("OrdersDatabase", "Network"),
                     ("OrdersDatabase", "Encryption"), ("OrdersDatabase", "Identity"),
                     ("OrdersDatabase", "Recovery"), ("InvoiceBucket", "Network"), ("ExportRole", "Identity")}


def test_repair_leaves_only_what_needs_a_person():
    before = copy.deepcopy(TEMPLATE)
    out, _ = repair(TEMPLATE)
    assert TEMPLATE == before
    left = report(out)["findings"]
    assert {(f["resource"], f["automatic"]) for f in left} == {("ExportRole", False), ("LegacyBatchServer", False)}
    assert DB_LITERAL not in json.dumps(out)
    ingress = out["Resources"]["AppSecurityGroup"]["Properties"]["SecurityGroupIngress"]
    assert [r["FromPort"] for r in ingress] == [443]
    assert repair(out)[1] == []


def test_repaired_template_is_valid_cloudformation():
    out, _ = repair(TEMPLATE)
    errors = [m for m in api.lint(json.dumps(out), regions=["us-east-1"]) if m.rule.id.startswith("E")]
    assert errors == []


def test_open_range_and_ipv6_are_caught():
    group = {"Resources": {"G": {"Type": "AWS::EC2::SecurityGroup", "Properties": {"SecurityGroupIngress": [
        {"IpProtocol": "tcp", "FromPort": 0, "ToPort": 65535, "CidrIpv6": "::/0"}]}}}}
    assert report(group)["verdict"] == "blocked"


def test_web_answers_and_refuses():
    assert client.post("/api/check", content=json.dumps(TEMPLATE)).json()["verdict"] == "blocked"
    assert client.post("/api/repair", content=json.dumps(TEMPLATE)).json()["report"]["blockers"] == 1
    for bad in ("", "[]", "{", '{"Resources": {"a b": {}}}', "[" * 100000):
        assert client.post("/api/check", content=bad).status_code == 422
    assert client.post("/api/check", content=" " * 200001).status_code == 413


def test_wrong_shapes_do_not_crash():
    for value in (None, "x", 5, [1], {"Ref": 3}):
        kinds = ("EC2::SecurityGroup", "RDS::DBInstance", "S3::Bucket", "IAM::Role", "ECS::Service",
                 "Lambda::Function", "Logs::LogGroup", "CloudWatch::Alarm")
        res = {f"R{i}": {"Type": f"AWS::{k}", "Properties": {key: value for key in (
            "SecurityGroupIngress", "Policies", "PolicyDocument", "Cluster", "Dimensions", "DesiredCount",
            "BackupRetentionPeriod", "PublicAccessBlockConfiguration")}} for i, k in enumerate(kinds)}
        repair({"Resources": res})
        report({"Resources": res})


def test_pipeline_gate_exit_codes(tmp_path):
    def run(template):
        path = tmp_path / "t.json"
        path.write_text(json.dumps(template))
        command = [sys.executable, "-m", "cutgate", str(path)]
        return subprocess.run(command, check=False, capture_output=True).returncode

    assert run(TEMPLATE) == 1
    assert run({"Resources": {"Q": {"Type": "AWS::SQS::Queue"}}}) == 0
    assert run({}) == 2
