import pytest
from fastapi.testclient import TestClient

from envgate.__main__ import main
from envgate.app import app
from envgate.gate import ORDER, check, deploy
from envgate.rules import apply_fix
from envgate.scenarios import SCENARIOS
from envgate.terraform import BASELINE, TerraformError

BY_ID = {s["id"]: s["terraform"] for s in SCENARIOS}
client = TestClient(app)


def rules_in(text):
    return {f["id"].split(":")[0] for f in check(text)["findings"]}


def fix_everything(text):
    for _ in range(10):
        findings = check(text)["findings"]
        if not findings:
            break
        text = apply_fix(text, findings[0]["id"])
    return text


def test_what_is_live_passes_with_an_empty_plan():
    report = check(BASELINE)
    assert report["passed"]
    assert all(not env["plan"] for env in report["environments"])


@pytest.mark.parametrize("name,expected", [
    ("debug", {"open-port", "db-public"}),
    ("uploads", {"bucket-unencrypted", "bucket-public", "iam-wildcard"}),
])
def test_risky_changes_are_blocked_and_their_fixes_clear_them(name, expected):
    assert rules_in(BY_ID[name]) == expected
    assert check(fix_everything(BY_ID[name]))["passed"]


def test_renaming_the_database_is_a_data_loss_replace():
    report = check(BY_ID["rename"])
    assert not report["passed"] and not report["findings"]
    assert [s["action"] for s in report["environments"][2]["plan"]] == ["replace"]


def test_scaling_passes_and_shows_the_cost():
    report = check(BY_ID["scale"])
    assert report["passed"]
    assert report["environments"][2]["cost_delta"] == 6 * 70


def test_production_only_rules_read_each_environment():
    text = BASELINE.replace("multi_az                = var.multi_az", "multi_az                = false")
    [finding] = check(text)["findings"]
    assert finding["environments"] == ["prod"]
    assert check(apply_fix(text, finding["id"]))["passed"]


@pytest.mark.parametrize("old,new,rule", [
    ("storage_encrypted       = true", "storage_encrypted       = false", "db-unencrypted"),
    ("endpoint_public_access = false", "endpoint_public_access = true", "eks-public"),
    ('["api", "audit", "authenticator"]', '["api"]', "eks-no-audit"),
    ('protocol = "HTTPS"', 'protocol = "HTTP"', "plain-http"),
    ("block_public_policy     = true", "block_public_policy     = false", "bucket-public"),
])
def test_single_setting_rules(old, new, rule):
    text = BASELINE.replace(old, new)
    assert text != BASELINE
    assert rules_in(text) == {rule}
    assert check(fix_everything(text))["passed"]


def test_environments_are_taken_in_order():
    assert deploy(BASELINE, "prod", ["dev"], False)["status"] == "refused"
    done = []
    for env in ORDER:
        assert deploy(BASELINE, env, done, False)["status"] == "healthy"
        done.append(env)


def test_failed_health_check_rolls_back_and_blocked_changes_never_deploy():
    assert deploy(BASELINE, "dev", [], True)["status"] == "rolled_back"
    assert deploy(BY_ID["debug"], "dev", [], False)["status"] == "refused"


def test_bad_terraform_is_reported():
    with pytest.raises(TerraformError):
        check('resource "aws_vpc" {')
    assert client.post("/api/check", json={"terraform": "nonsense {"}).status_code == 422


def test_api_and_page():
    assert client.get("/health").json() == {"status": "ok"}
    assert "promotion gate" in client.get("/").text
    assert len(client.get("/api/scenarios").json()) == 4


def test_command_line_exit_code(tmp_path):
    path = tmp_path / "main.tf"
    path.write_text(BY_ID["rename"])
    assert main([str(path)]) == 1
    path.write_text(BASELINE)
    assert main([str(path)]) == 0
