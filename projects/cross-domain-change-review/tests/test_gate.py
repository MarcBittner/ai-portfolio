import json

import pytest
from fastapi.testclient import TestClient

from changereview import gate
from changereview.api import app, plans
from changereview.changes import CHANGES, settings_for
from changereview.settings import DEFAULTS, key

client = TestClient(app)


def rules_for(settings):
    return sorted(f["rule"] for f in gate.review(plans()[key(settings)])["findings"])


def test_every_setting_has_a_recorded_plan():
    assert len(plans()) == 96


def test_the_platform_as_it_stands_passes():
    assert rules_for(DEFAULTS) == []


@pytest.mark.parametrize(("change", "expected"), [("41", ["boundary"]), ("42", ["backups", "copies", "standby"]), ("43", ["access", "images"]), ("44", [])])
def test_each_merge_request(change, expected):
    assert rules_for(settings_for(next(c for c in CHANGES if c["id"] == change))) == expected


def test_reporting_sync_is_caught_on_both_resources():
    hits = gate.review(plans()[key({**DEFAULTS, "reporting_sync": True})])["findings"][0]["hits"]
    assert sorted(h["address"] for h in hits) == ["aws_security_group_rule.reporting[0]", "aws_vpc_peering_connection.reporting[0]"]


def test_zone_loss_follows_the_plan():
    assert all(r["ok"] for r in gate.zone_loss(plans()[key(DEFAULTS)]))
    lost = gate.zone_loss(plans()[key({**DEFAULTS, "guard_copies": 1, "db_standby": False})])
    assert [r["part"] for r in lost if not r["ok"]] == ["xd-audit database", "guard service"]


def test_deleting_a_data_store_is_blocked():
    plan = {"resource_changes": [{"address": "aws_db_instance.audit", "type": "aws_db_instance", "change": {"actions": ["delete", "create"], "after": {"multi_az": True, "backup_retention_period": 14, "storage_encrypted": True}}}]}
    assert [f["rule"] for f in gate.review(plan)["findings"]] == ["destroys"]


def test_gate_command_exit_codes(tmp_path, capsys):
    good, bad, junk = tmp_path / "good.json", tmp_path / "bad.json", tmp_path / "junk.json"
    good.write_text(json.dumps(plans()[key(DEFAULTS)]))
    bad.write_text(json.dumps(plans()[key({**DEFAULTS, "broad_access": True})]))
    junk.write_text("{}")
    assert [gate.main([str(p)]) for p in (good, bad, junk)] == [0, 1, 2]
    assert "BLOCK access" in capsys.readouterr().out


def test_api_run_and_pasted_plan():
    assert client.get("/health").json() == {"ok": True, "plans": 96}
    assert client.get("/api/run", params={"reporting_sync": True}).json()["blocked"] is True
    assert client.get("/api/run", params={"backup_days": 3}).status_code == 422
    assert client.post("/api/check", content=json.dumps(plans()[key(DEFAULTS)])).json()["blocked"] is False
    for body, status in (("not json", 422), ("[1]", 422), ('{"resource_changes": [1]}', 422), ("[" * 100_000, 422), ("x" * 200_001, 413)):
        assert client.post("/api/check", content=body).status_code == status
