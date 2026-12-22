import pytest
from fastapi.testclient import TestClient

from buildgate.app import app
from buildgate.cli import main
from buildgate.core import Board, Refused, diagnose


def test_drifted_bench_blocks_and_needs_a_fresh_run():
    board = Board()
    assert board.view("leo-payload")["blockers"] == ["Bench configuration", "Bench test evidence"]
    with pytest.raises(Refused):
        board.run_bench("leo-payload")
    board.reapply_config("leo-payload")
    assert board.view("leo-payload")["blockers"] == ["Bench test evidence"]
    board.run_bench("leo-payload")
    assert board.view("leo-payload")["verdict"] == "Ready"


def test_failed_bench_stays_blocked_and_log_is_diagnosed():
    board = Board()
    board.run_bench("uav-datalink")
    view = board.view("uav-datalink")
    assert view["verdict"] == "Blocked"
    found = view["stages"][-1]["diagnosis"]
    assert found["line"] == 3 and "reacquire" in found["cause"]
    with pytest.raises(Refused):
        board.promote("uav-datalink", "A. Engineer")


def test_diagnose_unknown_and_clean():
    assert diagnose("all good") is None
    assert "No known pattern" in diagnose("ERROR something new")["cause"]


def test_promote_then_roll_back():
    board = Board()
    with pytest.raises(Refused):
        board.promote("launch-telemetry", "  ")
    board.promote("launch-telemetry", "A. Engineer")
    assert board.view("launch-telemetry")["verdict"] == "On flight unit"
    with pytest.raises(Refused):
        board.rollback("launch-telemetry", "A. Engineer", "")
    board.rollback("launch-telemetry", "A. Engineer", "telemetry dropouts")
    view = board.view("launch-telemetry")
    assert view["flight_version"] == "1.9.3" and view["previous_version"] is None
    assert "telemetry dropouts" in board.release_record("launch-telemetry")


def test_api_enforces_the_gate():
    client = TestClient(app)
    client.post("/api/reset")
    assert client.get("/health").status_code == 200
    assert "Flight build release gate" in client.get("/").text
    refused = client.post("/api/programs/leo-payload/promote", json={"approver": "A. Engineer"})
    assert refused.status_code == 409 and "Bench configuration" in refused.json()["detail"]
    assert client.post("/api/programs/nope/run-bench").status_code == 404
    assert client.get("/api/programs/nope/record").status_code == 404


def test_cli_exit_code(capsys):
    assert main(["launch-telemetry"]) == 0
    assert main(["leo-payload"]) == 1
    assert main([]) == 2
