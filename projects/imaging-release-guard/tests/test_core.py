import copy
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from releaseguard import cli, drift, plan, policy, release
from releaseguard.api import app

ROOT = Path(__file__).parents[1]
ALL = drift.EDIT_IDS


def test_committed_plan_covers_every_service_in_terraform():
    declared = re.findall(r"^\s+([a-z-]+)\s+= \{ port", (ROOT / "terraform/main.tf").read_text(), re.M)
    assert sorted(declared) == sorted(release.BY_ID)
    for name in declared:
        assert f'module.service["{name}"].aws_security_group.tasks' in plan.resources()


def test_reviewed_plan_passes_every_check():
    assert policy.passes(policy.evaluate(plan.resources()))


@pytest.mark.parametrize(
    ("address", "attribute", "value"),
    [
        ("module.orders_db.aws_db_instance.this", "storage_encrypted", False),
        ("module.orders_db.aws_db_instance.this", "publicly_accessible", True),
        ("module.orders_db.aws_db_instance.this", "backup_retention_period", 3),
        ("module.reports.aws_s3_bucket_public_access_block.this", "ignore_public_acls", False),
    ],
)
def test_a_bad_change_fails_the_plan_check(address, attribute, value):
    res = copy.deepcopy(plan.resources())
    res[address]["values"][attribute] = value
    assert not policy.passes(policy.evaluate(res))


def test_missing_encryption_fails():
    res = {a: r for a, r in plan.resources().items() if r["type"] != "aws_s3_bucket_server_side_encryption_configuration"}
    assert not policy.passes(policy.evaluate(res))


def test_drift_reports_exactly_the_hand_edits():
    found = drift.check(set())
    assert {f["id"] for f in found["findings"]} == ALL
    assert found["blocked"] == ["imaging-gateway", "order-intake", "report-delivery"]
    assert drift.check(ALL)["findings"] == []


def test_drift_blocks_release_until_reverted():
    assert release.run("report-delivery", "clean", "canary", set())["outcome"] == "blocked"
    assert release.run("report-delivery", "clean", "canary", {"reports-public"})["outcome"] == "promoted"


@pytest.mark.parametrize("scenario", ["errors", "latency", "stalled"])
@pytest.mark.parametrize("strategy", ["canary", "bluegreen"])
def test_every_fault_rolls_back(scenario, strategy):
    r = release.run("scheduling", scenario, strategy, set())
    assert r["outcome"] == "rolled_back"
    assert r["terraform_weights"]["green"] == 0


def test_canary_exposes_fewer_orders_than_blue_green():
    canary = release.run("scheduling", "stalled", "canary", set())
    assert canary["orders_on_fault"] < release.run("scheduling", "stalled", "bluegreen", set())["orders_on_fault"]
    assert [c["name"] for c in canary["steps"][-1]["checks"] if not c["ok"]] == ["Orders stuck"]


def test_cli_exit_codes(tmp_path):
    assert cli.main([str(plan.PLAN)]) == 0
    live = tmp_path / "live.json"
    live.write_text(plan.PLAN.read_text().replace('"backup_retention_period": 14', '"backup_retention_period": 1'))
    assert cli.main([str(plan.PLAN), str(live)]) == 1


def test_api():
    client = TestClient(app)
    assert client.get("/health").json() == {"status": "ok"}
    assert "release guard" in client.get("/").text
    assert len(client.get("/api/pathway").json()["services"]) == 4
    body = {"service": "scheduling", "scenario": "clean", "strategy": "canary"}
    assert client.post("/api/release", json=body).json()["outcome"] == "promoted"
    assert client.post("/api/release", json=body | {"service": "nope"}).status_code == 422
