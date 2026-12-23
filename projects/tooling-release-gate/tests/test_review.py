from fastapi.testclient import TestClient

from toolgate.app import app
from toolgate.review import change_record, review

client = TestClient(app)
GOOD = ["C1", "C2", "C3", "C5", "C6"]


def status(result, rid):
    return next(r for r in result["requirements"] if r["id"] == rid)["status"]


def test_baseline_is_blocked():
    result = review([], [])
    assert not result["ready"]
    assert [status(result, r) for r in ("R1", "R2", "R3", "R5", "R6")] == ["fail", "fail", "pass", "fail", "fail"]
    assert next(f for f in result["failures"] if f["id"] == "F1")["rpn"] == 270


def test_predictions_do_not_release_tooling():
    result = review(GOOD, [])
    assert not result["ready"]
    assert status(result, "R2") == "unproven"
    assert all(r["status"] != "fail" for r in result["requirements"])


def test_retests_release_tooling():
    result = review(GOOD, GOOD)
    assert result["ready"] and result["blockers"] == []
    assert result["schedule"] == {"retest_days": 12, "float_days": 3}


def test_smaller_battery_trades_mass_for_run_time():
    result = review(["C4"], [])
    assert status(result, "R3") == "fail"
    assert next(r for r in result["requirements"] if r["id"] == "R1")["value"] == 877


def test_without_the_one_piece_trim_cost_fails():
    assert status(review(["C1", "C2", "C3", "C5"], []), "R4") == "fail"


def test_change_record_says_draft_until_evidence_is_in():
    assert "DO NOT CUT TOOLING" in change_record(GOOD, [])
    assert "RELEASED FOR TOOLING" in change_record(GOOD, GOOD)


def test_api():
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/").status_code == 200
    assert client.post("/api/review", json={"changes": ["C9"]}).status_code == 422
    assert client.post("/api/review", json={"retested": ["C1"]}).status_code == 409
    assert client.post("/api/change-record", json={}).status_code == 409
    assert "Rubber motor mount" in client.post("/api/change-record", json={"changes": ["C2"]}).text
