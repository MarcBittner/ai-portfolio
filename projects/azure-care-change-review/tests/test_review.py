import pytest
from fastapi.testclient import TestClient

from carereview import terraform
from carereview.api import app
from carereview.changes import CHANGES
from carereview.review import review

client = TestClient(app)


@pytest.mark.parametrize(
    ("change", "failed", "missed"),
    [
        ("main", [], []),
        ("enrollment", [], []),
        ("one-region", [], [0]),
        ("vendor-access", ["No path from the public internet to member data"], []),
        ("cheap-storage", [], [1]),
        ("trim-logs", ["Access to care plans is logged and kept"], []),
    ],
)
def test_each_proposed_change(change, failed, missed):
    result = review(change)
    assert [c["title"] for c in result["checks"] if not c["passed"]] == failed
    assert [i for i, j in enumerate(result["drill"]) if not j["met"]] == missed
    assert result["blocked"] == bool(failed or missed)


def test_every_change_is_listed_in_the_cases_above():
    assert set(CHANGES) == {"main", "enrollment", "one-region", "vendor-access", "cheap-storage", "trim-logs"}


def test_cost_moves_with_the_change():
    assert review("one-region")["cost_proposed"] < review("main")["cost_proposed"] < review("enrollment")["cost_proposed"]


def test_hand_edit_is_reviewed():
    text = terraform.base_files()["data.tf"].replace('mode          = "Automatic"', 'mode          = "Manual"')
    result = review("main", {"data.tf": text})
    assert result["verdict"] == "Blocked: 1 recovery target missed"
    assert "+    mode" in result["diff"]


@pytest.mark.parametrize(
    ("file", "old", "new", "failed"),
    [
        ("security.tf", "purge_protection_enabled      = true", "purge_protection_enabled      = false", "Keys and secrets cannot be destroyed"),
        ("security.tf", '"Key Vault Secrets User"', '"Owner"', "Every access is by a named identity"),
        ("app.tf", "https_only          = true", "https_only          = false", "Member data is encrypted in transit"),
        ("edge.tf", '"Prevention"', '"Detection"', "Web firewall blocks attacks"),
        ("monitor.tf", "action_group_id = azurerm_monitor_action_group.oncall.id", "", None),
    ],
)
def test_one_broken_safeguard(file, old, new, failed):
    base = terraform.base_files()[file]
    assert old in base
    result = review("main", {file: base.replace(old, new)})
    broken = [c["title"] for c in result["checks"] if not c["passed"]]
    assert broken == ([failed] if failed else [])


def test_api_review_and_errors():
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/").status_code == 200
    assert client.post("/api/review", json={"change": "main"}).json()["blocked"] is False
    assert "Change record" in client.post("/api/review", json={"change": "one-region"}).json()["record"]
    bad = client.post("/api/review", json={"change": "main", "files": {"data.tf": 'resource "x" {'}})
    assert bad.status_code == 422 and "data.tf" in bad.json()["detail"]
    assert client.post("/api/review", json={"change": "nope"}).status_code == 404
    assert client.post("/api/review", json={"change": "main", "files": {"other.tf": ""}}).status_code == 422
