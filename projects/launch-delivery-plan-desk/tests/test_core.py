from launch_desk.data import BROKEN_PLAN_TEXT, PLAN_TEXT, UPDATES_TEXT
from launch_desk.plan import build
from launch_desk.review import assess, expected_pct, narrative


def test_schedule_and_critical_path():
    p = build(PLAN_TEXT)
    assert not p.problems
    assert p.launch_week == 16
    assert p.get("M5").start == 8
    assert [m.id for m in p.milestones if m.critical] == ["M1", "M2", "M4", "M5", "M7", "M8"]


def test_unowned_unmeasured_unknown_and_cycle_are_reported():
    kinds = {x["kind"] for x in build(BROKEN_PLAN_TEXT).problems}
    assert {"no-owner", "no-measure", "unknown-dependency", "cycle"} <= kinds


def test_bad_rows_are_reported_not_dropped():
    p = build("M1 | a | b | zero | - | c\nM2 | only | three")
    assert [x["kind"] for x in p.problems] == ["duration", "format"]


def test_expected_percent():
    assert (expected_pct(4, 8, 4), expected_pct(4, 8, 6), expected_pct(4, 8, 9)) == (0, 50, 100)


def test_week6_review_flags_blocker_and_slip():
    a = assess(build(PLAN_TEXT), UPDATES_TEXT, 6)
    m = {r["id"]: r for r in a["milestones"]}
    assert m["M1"]["health"] == "done" and m["M2"]["health"] == "red"
    assert m["M5"]["health"] == "amber"
    assert a["slip_weeks"] > 0 and a["confidence"]["band"] != "go"
    assert any(d["milestone"] == "M2" for d in a["decisions"])
    assert all(r["source"] for r in a["risks"])


def test_on_track_programme_is_go():
    upd = "M1|100|no|d\nM2|100|no|d\nM3|100|no|d\nM4|50|no|t\nM6|100|no|d"
    a = assess(build(PLAN_TEXT), upd, 6)
    assert a["slip_weeks"] == 0 and a["confidence"]["band"] == "go"


def test_unknown_update_id_is_an_error_not_applied():
    a = assess(build(PLAN_TEXT), "M99|10|no|x\nM1|abc|no|x", 2)
    assert len(a["errors"]) == 2


def test_spanish_and_english_summaries_carry_the_same_facts():
    a = assess(build(PLAN_TEXT), UPDATES_TEXT, 6)
    es, en = narrative(a, "es"), narrative(a, "en")
    assert "Confianza de lanzamiento" in es and "Launch confidence" in en
    assert f"{a['confidence']['score']}/100" in es and f"{a['confidence']['score']}/100" in en
    assert es.count("Riesgo:") == en.count("Risk:")
