import json
import os
import shutil

import pytest
from fastapi.testclient import TestClient

from stackgate.__main__ import main
from stackgate.app import app
from stackgate.rules import FIXES, review
from stackgate.stack import template

client = TestClient(app)


def test_starting_stack_is_blocked_with_every_finding():
    result = review(template([]))
    assert not result["passes"]
    assert {f["id"] for f in result["findings"]} == set(FIXES)
    assert result["counts"] == {"govcloud": 3, "control": 8, "cost": 2}


@pytest.mark.parametrize("name", list(FIXES))
def test_each_fix_closes_only_its_own_finding(name):
    assert {f["id"] for f in review(template([name]))["findings"]} == set(FIXES) - {name}


def test_all_fixes_pass_and_meet_every_control():
    result = review(template(list(FIXES)))
    assert result["passes"] and not result["findings"]
    assert all(c["met"] for c in result["controls"])


def test_cost_moves_with_the_fixes():
    base = review(template([]))["monthly"]
    assert review(template(["s3_endpoint"]))["monthly"] == base - 330
    assert review(template(["gp3"]))["monthly"] == base - 24
    assert review(template(["database"]))["monthly"] > base


def test_templates_match_what_cdk_synthesizes():
    if not shutil.which("node"):
        pytest.skip("CDK synthesis needs Node")
    # CDK refuses a package cache whose parent folders other users can write to, as on shared build machines.
    os.environ.setdefault("JSII_RUNTIME_PACKAGE_CACHE", "disabled")
    pytest.importorskip("aws_cdk")
    from synth import OUT, render

    assert (OUT / "base.json").read_text() == render(frozenset())
    for name in FIXES:
        assert (OUT / f"{name}.json").read_text() == render(frozenset({name})), name
    assert template(list(FIXES)) == json.loads(render(frozenset(FIXES)))


def test_api_and_evidence():
    assert client.get("/health").json() == {"ok": True}
    assert client.get("/api/review?fix=nope").status_code == 422
    rows = client.get("/api/evidence.csv").text.splitlines()
    assert len(rows) == 9 and "not met" in rows[1]


@pytest.mark.parametrize("bad", ["", "[]", "{}", '{"Resources": {}}', '{"Resources": {"a": 1}}', "x" * 10])
def test_bad_upload_is_refused(bad):
    assert client.post("/api/check", json={"template": bad}).status_code == 422


@pytest.mark.parametrize("odd", [
    {"Type": "AWS::RDS::DBInstance", "Properties": {"BackupRetentionPeriod": {"Ref": "Days"}, "StorageEncrypted": True,
                                                    "MultiAZ": True}},
    {"Type": "AWS::IAM::Policy", "Properties": {"PolicyDocument": {"Statement": [{"Effect": "Allow",
     "Action": [{"Ref": "A"}], "Resource": "*"}]}}},
])
def test_intrinsic_values_never_crash_the_check(odd):
    response = client.post("/api/check", json={"template": json.dumps({"Resources": {"r": odd}})})
    assert response.status_code in (200, 422)


def test_ci_step_exit_code(tmp_path, capsys):
    bad, good = tmp_path / "bad.json", tmp_path / "good.json"
    bad.write_text(json.dumps(template([])))
    good.write_text(json.dumps(template(list(FIXES))))
    assert main([str(good)]) == 0
    assert main([str(bad)]) == 1
    assert "CloudFront" in capsys.readouterr().out
