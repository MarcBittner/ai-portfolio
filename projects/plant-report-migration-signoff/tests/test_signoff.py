from fastapi.testclient import TestClient

from signoff import note
from signoff.api import create_app
from signoff.engine import Project, Refused

GOOD = ["uom", "canceled", "interco", "promise"]


def differ(project):
    return {r["key"]: r["differ"] for r in project.state()["reports"]}


def refused(fn, *args):
    try:
        fn(*args)
    except Refused as e:
        return str(e)
    raise AssertionError("not refused")


def test_new_load_starts_wrong_and_cannot_be_signed():
    p = Project()
    assert all(differ(p).values())
    assert "Not signed" in refused(p.sign_off, "revenue")


def test_fixed_hour_shift_is_refused_in_any_order():
    for first in ([], GOOD):
        p = Project()
        for key in first:
            p.merge(key)
        check = p.preview("minus5")
        assert check["lines_broken"] and "Brno" in check["broken_plants"]
        assert "Brno" in refused(p.merge, "minus5")


def test_every_good_change_merges_in_any_order():
    for order in (GOOD, GOOD[::-1]):
        p = Project()
        p.send_back("minus5", "try the plant time zone")
        for key in ["tz", *order]:
            p.merge(key)
        assert p.state()["matching"] == 27


def test_review_then_sign_off_everything():
    p = Project()
    for key in GOOD:
        p.merge(key)
    assert any(differ(p).values())
    p.send_back("minus5", "Brno is not five hours from UTC.")
    p.merge("tz")
    assert differ(p) == {"revenue": 0, "units": 0, "ontime": 0}
    for report in ("revenue", "units", "ontime"):
        p.sign_off(report)
    assert [r["status"] for r in p.state()["reports"]] == ["Signed off"] * 3


def test_drill_down_names_the_cause():
    p = Project()
    lines = p.lines_behind("revenue", "Toledo", "2026-09")["lines"]
    reasons = " ".join(row["why"] for row in lines)
    for cause in ("canceled line", "own company", "boxes of", "UTC date"):
        assert cause in reasons


def test_send_back_needs_a_note():
    assert "one line" in refused(Project().send_back, "minus5", "  ")


def test_note_rejects_invented_numbers_and_missing_reports():
    state = Project().state()
    names = [r["name"] for r in state["reports"]]
    bad = " ".join(names) + " keep the old report, done by 2031"
    assert note.draft(state, lambda *_: (bad, "m"))["source"].startswith("Fixed template")
    assert note.draft(state, lambda *_: ("All fine", "m"))["source"].startswith("Fixed template")
    good = note.template(state)
    assert note.draft(state, lambda *_: (good, "m"))["source"] == "m"


def test_api_flow():
    c = TestClient(create_app())
    assert c.get("/health").json() == {"status": "ok"}
    assert c.get("/").status_code == 200
    assert c.post("/api/reports/units/sign-off").status_code == 409
    assert c.post("/api/changes/uom/merge").json()["merged"][0]["key"] == "uom"
    assert c.get("/api/changes/uom/preview").status_code == 409
    assert c.post("/api/reset").json()["merged"] == []
