import json

import pytest

from checkdesk import data, engine
from checkdesk.app import handle


def failing(programs, key):
    return {c["id"] for c in next(p for p in programs if p["program"] == key)["checks"] if not c["passed"]}


def test_one_suite_finds_each_programs_own_faults():
    found = engine.overview()
    assert failing(found, "renewals") == set()
    assert failing(found, "permits") == {"status", "date_order", "office"}
    assert failing(found, "grants") == {"required", "fresh"}


def test_added_duplicate_record_is_caught_in_its_program_only():
    record = {"app_id": "R-1001", "person_id": "M900", "office_id": "N1", "submitted_on": "2026-12-30",
              "status": "approved", "fee": 25}
    status, out = handle("/api/run", json.dumps({"program": "renewals", "record": record}).encode())
    assert status == 200
    assert failing(out["programs"], "renewals") == {"unique_id"}
    assert "R-1001" not in str(failing(out["programs"], "grants"))


@pytest.mark.parametrize(("program", "change", "blocked", "broken"), [
    ("renewals", "region_history", True, {"unique_id", "fee_total"}),
    ("permits", "region_inner", True, {"no_lost_rows", "fee_total"}),
    ("permits", "region_current", False, set()),
])
def test_a_change_is_blocked_only_when_it_makes_the_data_worse(program, change, blocked, broken):
    found = engine.review(program, change)
    assert found["blocked"] is blocked
    assert {c["id"] for c in found["evidence"]} == broken


def test_a_blocked_change_cannot_be_approved():
    with pytest.raises(ValueError, match="blocked"):
        engine.approve("renewals", "region_history", "Sam Lee")
    assert "Sam Lee" in engine.approve("renewals", "region_current", "Sam Lee")["record"]


@pytest.mark.parametrize(("path", "body", "field"), [
    ("/api/run", {"program": "x"}, "program"),
    ("/api/run", {"max_age_days": 0}, "max_age_days"),
    ("/api/run", {"record": {"submitted_on": "tomorrow"}}, "record.submitted_on"),
    ("/api/review", {"program": "permits", "change": "drop table"}, "change"),
    ("/api/approve", {"program": "permits", "change": "region_current", "reviewer": ""}, "reviewer"),
])
def test_wrong_input_names_the_field(path, body, field):
    status, out = handle(path, json.dumps(body).encode())
    assert status == 422
    assert out["error"].startswith(field + ":")


def test_every_program_maps_onto_the_same_model():
    for key in data.PROGRAMS:
        assert engine.run_suite(key, data.BASE_SQL[key], [], 365)["rows"] == len(data.raw_rows(key))
