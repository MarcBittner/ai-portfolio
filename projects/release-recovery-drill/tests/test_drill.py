import pytest
from fastapi.testclient import TestClient

from recoverdrill.app import app
from recoverdrill.drill import DrillError, run
from recoverdrill.gate import main
from recoverdrill.releases import RELEASES, SQL_DIR, classify, rollback_safe


def failing(result):
    return [c["name"] for c in result["checks"] if not c["ok"]]


@pytest.mark.parametrize("release", RELEASES)
def test_gate_prediction_matches_the_drill(release):
    after = run(release, ["upgrade", "rollback"])
    assert after["healthy"] == rollback_safe(RELEASES[release].sql)


@pytest.mark.parametrize("release", RELEASES)
def test_healthy_before_and_after_deploy_except_the_destroyed_data(release):
    assert run(release, [])["healthy"]
    expected = ["Reviewers' notes match the backup"] if release == "2.3-drop-review-notes" else []
    assert failing(run(release, ["upgrade"])) == expected


def test_rename_rollback_breaks_api_and_worker():
    assert failing(run("2.2-rename-owner", ["upgrade", "rollback"])) == [
        "API can read workflow runs", "Agent worker can handle every queued job"]


def test_restore_alone_loses_writes_and_leaves_queue_and_index_ahead():
    assert failing(run("2.2-rename-owner", ["upgrade", "restore"])) == [
        "Agent worker can handle every queued job", "Every run a user submitted is still there",
        "Search matches the database"]


@pytest.mark.parametrize("release", ["2.2-rename-owner", "2.3-drop-review-notes"])
def test_full_recovery(release):
    assert run(release, ["upgrade", "restore", "replay", "requeue", "reindex"])["healthy"]


def test_order_of_actions_is_enforced():
    with pytest.raises(DrillError):
        run("2.1-add-priority", ["rollback"])
    with pytest.raises(DrillError):
        run("2.1-add-priority", ["upgrade", "replay"])


def test_unknown_statement_is_unsafe():
    assert classify("DROP TABLE runs;")[0]["kind"] == "unknown"
    assert not rollback_safe("ALTER TABLE runs ADD COLUMN x TEXT NOT NULL;")


def test_gate_exit_codes():
    assert main([str(SQL_DIR / "2.1-add-priority.sql")]) == 0
    assert main([str(SQL_DIR / "2.3-drop-review-notes.sql")]) == 1
    assert main([]) == 2


def test_api():
    client = TestClient(app)
    assert client.get("/health").json() == {"status": "ok"}
    assert len(client.get("/api/releases").json()) == 4
    assert "can you get back" in client.get("/").text
    assert client.post("/api/drill", json={"release": "nope"}).status_code == 409
    assert client.post("/api/drill", json={"release": "2.1-add-priority", "actions": ["upgrade"]}).json()["deployed"]
