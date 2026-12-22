import pytest
from fastapi.testclient import TestClient

from member_sync.api import app


@pytest.fixture
def client():
    c = TestClient(app)
    c.post("/api/reset", json={})
    return c


def run(client, bank="healthy"):
    return client.post("/api/run", json={"bank": bank}).json()


def statuses(state):
    return {a["name"]: a["status"] for a in state["run"]["activities"]}


def member(state, source_id):
    return next(g for g in state["golden"] if source_id in g["sources"])


def test_first_load_holds_bad_rows_and_merges_shared_people(client):
    state = run(client)
    assert state["run"]["status"] == "Succeeded"
    assert sorted(q["source_id"] for q in state["quarantine"]) == ["B-0044", "B-0052", "C-0007"]
    assert member(state, "C-0031")["sources"].count("-0031") == 2
    assert member(state, "C-0033")["email"] == "new.address33@example.net"
    assert state["pending"] == 0


def test_a_second_run_moves_nothing(client):
    first = run(client)
    second = run(client)
    assert second["golden"] == first["golden"]
    assert [a["rows"] for a in second["run"]["activities"][:4]] == [0, 0, 0, 0]


def test_change_capture_applies_updates_deletes_and_holds_a_balance_jump(client):
    before = run(client)
    client.post("/api/next-day", json={})
    state = run(client)
    assert state["run"]["activities"][0]["rows"] == 3
    assert member(state, "C-0003")["phone"] == "360-555-9003"
    assert not any("B-0058" in g["sources"] for g in state["golden"])
    assert member(state, "C-0012")["balance"] == member(before, "C-0012")["balance"]
    assert any(q["field"] == "balance" and q["source_id"] == "C-0012" for q in state["quarantine"])


def test_timeouts_are_retried(client):
    state = run(client, "flaky")
    assert state["run"]["status"] == "Succeeded"
    assert state["run"]["activities"][1]["attempts"] == 3


def test_failed_run_publishes_nothing_and_restarts_from_the_failed_activity(client):
    failed = run(client, "down")
    assert failed["run"]["status"] == "Failed"
    assert statuses(failed)["ApplyChanges"] == "Skipped"
    assert failed["golden"] == [] and failed["pending"] == 70
    resumed = run(client)
    assert statuses(resumed)["CopyCoreChanges"] == "Reused"
    assert resumed["source_records"] == 67 and resumed["pending"] == 0


def test_release_rechecks_the_corrected_value(client):
    held = next(q for q in run(client)["quarantine"] if q["source_id"] == "C-0007")
    url = f"/api/quarantine/{held['id']}/release"
    assert client.post(url, json={"value": "still wrong"}).status_code == 422
    state = client.post(url, json={"value": "ben@example.com"}).json()
    assert member(state, "C-0007")["email"] == "ben@example.com"
    assert client.post(url, json={"value": "ben@example.com"}).status_code == 404


def test_index_changes_the_query_plan(client):
    t = client.post("/api/tuning", json={}).json()
    assert "SCAN" in t["before"]["plan"] and "ix_txn_member" in t["after"]["plan"]
