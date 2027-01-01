"""The two scorers on the recorded wafers."""
import numpy as np
import pytest

from rolloutdesk import desk, notebook
from rolloutdesk.main import Settings
from rolloutdesk.store import store


def checks(fab, *kinds):
    decision, found = desk.replay(fab, kinds, 2.0)
    return decision, {c["id"]: c for c in found}


def test_t_squared_by_hand():
    # One feature pair, independent, spreads 2 and 1: distance (4/2)^2 + (1/1)^2 = 5.
    model = {"mean": np.array([10.0, 5.0]), "inverse": np.diag([1 / 4, 1.0])}
    assert notebook.score(np.array([[14.0, 6.0]]), model)[0] == pytest.approx(5)


def test_sql_and_numpy_agree_once_the_window_is_right():
    for fab in desk.FAB:
        for model in ("common", fab):
            a, b = store().scores["notebook", fab, model], store().scores["fixed", fab, model]
            assert np.allclose(a, b, rtol=1e-6, atol=1e-6)


def test_a_fixed_count_of_readings_only_fits_the_lab_rate():
    counts = {}
    for fab, number in (("alder", 1), ("brack", 2), ("corran", 3)):
        cuts = store().trace(number * 1000)["cuts"]
        counts[fab] = (cuts["shipped"][0], cuts["fixed"][0])
    # 30 s of etch is 60, 30 and 150 readings. At one a second only 45 are left before the trace ends.
    assert counts == {"alder": (60, 60), "brack": (45, 30), "corran": (60, 150)}


def test_the_same_fault_is_loud_at_one_fab_and_quiet_at_another():
    _, loud = checks("brack")
    _, quiet = checks("corran")
    assert loud["same"]["extra"] > 200 and loud["same"]["quiet"] == 0
    assert quiet["same"]["quiet"] == 13 and quiet["same"]["extra"] == 0
    assert quiet["false"]["count"] == 0  # a false alarm count alone would have passed it


def test_fix_then_next_problem_then_recovery_at_brackwater():
    assert checks("brack")[0] == "hold"
    decision, by = checks("brack", "window")
    assert decision == "silent" and [i for i, c in by.items() if not c["ok"]] == ["false"]
    assert checks("brack", "window", "own")[0] == "on"


def test_raising_the_limit_is_cheap_and_loses_bad_wafers():
    decision, by = checks("dun", "raise")
    assert by["false"]["ok"] and not by["proof"]["ok"] and decision == "silent"
    assert checks("dun", "own")[0] == "on"


def test_keeping_todays_limits_repairs_eastholm():
    decision, by = checks("east")
    assert decision == "silent" and by["back"]["lost"] == 2 and by["proof"]["ok"]
    assert checks("east", "keep")[0] == "on"


def test_an_upgrade_cannot_buy_proof():
    assert checks("fen")[0] == "hold"
    for kinds in (("upgrade",), ("own", "raise", "keep", "upgrade")):
        decision, by = checks("fen", *kinds)
        assert decision == "silent" and by["proof"]["needed"] == 9


def test_more_bad_wafers_are_only_asked_for_where_they_are_what_is_missing():
    def proof(fab):
        return next(c["text"] for c in desk.verdict(fab, (), 2.0)["checks"] if c["id"] == "proof")
    assert "9 more bad wafers" in proof("fen")
    assert "more bad wafer" not in proof("corran")  # it misses wafers; more of them would not help


def test_the_recommended_plan_does_what_it_says_when_replayed():
    for eng, ds in ((0, 0), (4, 1), (8, 5), (9, 7), (30, 30)):
        plan = desk.board(Settings(eng=eng, ds=ds))["plan"]
        after = desk.board(Settings(eng=eng, ds=ds, work=plan["work"]))
        assert [f["id"] for f in after["fabs"] if f["after"]["decision"] == "on"] == plan["on"]
        assert not after["over"] and (after["used"]["eng"], after["used"]["ds"]) == (plan["eng"], plan["ds"])


def test_default_plan_and_what_a_promise_changes():
    plan = desk.board(Settings())["plan"]
    assert plan["work"] == ["window", "own:dun", "keep:east"] and (plan["eng"], plan["ds"]) == (8, 4)
    other = desk.board(Settings(promised=["brack"]))["plan"]
    assert other["work"] == ["window", "own:brack", "keep:east"]
    more = desk.board(Settings())["one_more"]
    assert more == {"days": "1 engineer day and 2 data scientist days", "names": ["Brackwater"]}


def test_detail_shows_the_wafer_that_slips_through():
    d = desk.detail("corran", Settings())
    w = d["wafer"]
    assert w["bad"] and w["notebook"] > d["limit"] >= w["product"]
    assert w["product_window"] == [5, 17] and w["notebook_window"] == [5, 35]
    assert "59" in d["code"]["product"]
    assert desk.detail("brack", Settings())["wafer"]["bad"] is False
    assert "59" in desk.detail("dun", Settings())["code"]["product"]
    fixed = desk.detail("corran", Settings(work=["window"]))
    assert not fixed["wafer"]["differ"] and "59" not in fixed["code"]["product"]


def test_one_more_fab_does_not_switch_another_off():
    # 4 and 2 days buy the shared fix (4+1), which opens Corran Flats. One data scientist day more would
    # rather buy Dunmere and Eastholm, but Corran Flats would go back to hold.
    # Keeping it: a model for Brackwater makes 4+1 and 1+3, so 1 and 2 days more than the 4 and 2.
    b = desk.board(Settings(eng=4, ds=2, promised=[]))
    assert b["plan"]["on"] == ["alder", "corran"]
    assert b["one_more"] == {"days": "1 engineer day and 2 data scientist days", "names": ["Brackwater"]}
