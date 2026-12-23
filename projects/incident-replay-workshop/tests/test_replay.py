import pytest
from fastapi.testclient import TestClient

from replay.app import app
from replay.scenarios import SCENARIOS
from replay.sim import manual_steps, replay
from replay.workflow import compare

client = TestClient(app)


@pytest.mark.parametrize("sid", SCENARIOS)
def test_only_the_right_change_resolves(sid):
    for change in ("rollback", "quarantine", "stop_job", "restart", "scale", "failover"):
        resolved = replay(sid, manual_steps([change]))["resolved_minute"]
        assert (resolved is not None) == (change == SCENARIOS[sid]["fix"])


def test_slower_response_spends_more_budget():
    fast = replay("checkout", manual_steps(["rollback"]))
    slow = replay("checkout", manual_steps(["restart", "scale", "rollback"]))
    assert slow["budget_spent_pct"] > fast["budget_spent_pct"]


def test_harmful_changes_raise_the_error_rate():
    base = SCENARIOS["search"]["bad_rate"]
    assert replay("search", manual_steps(["scale"]))["series"][-1] > base
    assert replay("search", manual_steps(["restart"]))["series"][-1] < base
    assert replay("search", manual_steps(["restart", "deploys", "logs"]))["series"][-1] == base


def test_no_changes_after_resolution():
    run = replay("checkout", manual_steps(["rollback", "failover", "status"]))
    assert run["taken"] == ["rollback", "status"]


def test_evidence_check_avoids_the_wrong_change():
    assert not any(r["wrong_change"] for r in compare())
    unchecked = {r["scenario"]: r for r in compare(check_first=False)}
    assert [s for s, r in unchecked.items() if r["wrong_change"]] == ["notifications", "search"]
    assert unchecked["search"]["auto_minutes"] > unchecked["search"]["hand_minutes"]


def test_teaching_material_follows_the_run():
    body = {"scenario": "search", "actions": ["scale", "stop_job"]}
    review = client.post("/api/teach", json=body).json()["markdown"]
    assert "add more servers" in review and "without reading any evidence" in review
    assert "Talk outline" in client.post("/api/teach", json=body | {"format": "talk"}).json()["markdown"]
    assert "Step 2" in client.post("/api/teach", json=body | {"format": "workshop"}).json()["markdown"]


def test_api_rejects_unresolved_and_unknown():
    assert client.post("/api/teach", json={"scenario": "checkout"}).status_code == 409
    assert client.post("/api/run", json={"scenario": "checkout", "actions": ["reboot"]}).status_code == 422
    assert client.get("/health").json() == {"ok": True}
    assert "replaying the incident" in client.get("/").text
    assert "cause" not in client.get("/api/catalog").json()["scenarios"]["checkout"]
