import pytest
from fastapi.testclient import TestClient

from access_desk.api import create_app
from access_desk.core import Desk, Refused


def control(desk, cid):
    return next(c for c in desk.controls() if c["id"] == cid)


def test_offboarding_covers_both_companies_and_leaves_manual_apps_open():
    desk = Desk()
    steps = desk.offboard("p05")
    assert steps[0]["step"].startswith("Google Workspace")
    assert [s["result"] for s in steps if "Vendor portal" in s["step"]] == ["Needs a person: no admin API"]
    assert [x for x in desk.failures("leavers") if "Elif" in x] == ["Elif Aydin, Vendor portal (Tidewater)"]
    with pytest.raises(Refused):
        desk.decide("a12", "remove", " ")
    desk.decide("a12", "remove", "Deleted the seat in the portal")
    desk.offboard("p02")
    assert control(desk, "C1")["passing"]


def test_offboarding_twice_adds_no_evidence():
    desk = Desk()
    desk.offboard("p05")
    before = len(desk.log)
    desk.offboard("p05")
    assert len(desk.log) == before


def test_cannot_offboard_someone_who_is_staying():
    with pytest.raises(Refused):
        Desk().offboard("p01")


def test_flagged_account_needs_a_reason_and_leaver_cannot_be_kept():
    desk = Desk()
    with pytest.raises(Refused):
        desk.decide("a07", "keep", "")
    with pytest.raises(Refused):
        desk.decide("a10", "keep", "still needed")
    desk.decide("a07", "keep", "Runs payroll, approval ticket to follow")
    assert desk.accounts["a07"]["decision"] == "keep"


def test_finding_closes_only_when_the_check_passes():
    desk = Desk()
    desk.open_finding("C1", "IT removes leaver accounts by Friday")
    with pytest.raises(Refused):
        desk.verify_finding("C1")
    desk.offboard("p02")
    desk.offboard("p05")
    desk.decide("a12", "remove", "Deleted the seat")
    desk.verify_finding("C1")
    assert control(desk, "C1")["finding"]["state"] == "closed"


def test_one_action_appears_in_both_packs_under_each_programs_number():
    desk = Desk()
    desk.offboard("p02")
    for side, number in (("Kestrel", "KS-AC-03"), ("Tidewater", "TW-11")):
        row = next(c for c in desk.pack(side)["controls"] if c["control"] == number)
        assert any("Ben Vale" in e["subject"] for e in row["evidence"])


def test_api():
    client = TestClient(create_app())
    assert client.get("/health").json() == {"status": "ok"}
    assert "two SOC 2 programs" in client.get("/").text
    assert client.post("/api/access/a10", json={"decision": "keep"}).status_code == 409
    assert client.post("/api/access/zz", json={"decision": "keep"}).status_code == 404
    assert client.get("/api/pack/Nobody").status_code == 404
    assert client.get("/api/pack/Kestrel").headers["content-disposition"].endswith('soc2-kestrel.json"')
    assert client.post("/api/offboard/p05").json()["summary"]["leaver_accounts"] == 4
    assert client.post("/api/reset").json()["summary"]["leaver_accounts"] == 6
