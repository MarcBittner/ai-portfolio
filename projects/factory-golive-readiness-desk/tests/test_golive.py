from fastapi.testclient import TestClient

from golive import core
from golive.api import app

client = TestClient(app)


def open_checks(applied):
    result = client.post("/api/assess", json={"applied": applied}).json()
    return result, {c["id"] for c in result["checks"] if c["rows"]}


def test_factory_records_start_as_no_go_with_every_planted_fault_found():
    result, found = open_checks([])
    assert found == {c["id"] for c in core.CHECKS}
    assert (result["decision"], result["blockers"], result["warnings"]) == ("no-go", 7, 1)


def test_each_confirmed_fix_clears_its_own_check_and_no_other():
    every = {c["id"] for c in core.CHECKS}
    for check_id in every:
        assert open_checks([check_id])[1] == every - {check_id}, check_id


def test_go_only_once_no_blocker_is_open_and_the_note_says_so():
    blockers = [c["id"] for c in core.CHECKS if c["severity"] == "blocker"]
    assert open_checks(blockers[:-1])[0]["decision"] == "no-go"
    result, found = open_checks(blockers)
    assert (result["decision"], found) == ("go", {"unknown-supplier"})
    assert "GO" in result["note"] and "BOM lines need unit conversion" in result["note"]


def test_common_definitions_give_different_numbers_from_the_factorys_own():
    got = {m["name"]: (m["factory_value"], m["common_value"]) for m in client.get("/api/metrics").json()}
    assert got == {"On-time delivery": (87.5, 37.5), "Quality yield": (97.4, 85.2), "Safety": (0, 14.5)}
