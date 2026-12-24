"""Hand-made cases first, then random files against a full rebuild."""

import datetime as dt
import random

import pytest

from backfill import contract, data
from backfill.desk import Desk, SimulatedCrash

HEAD = "event_id,visitor_id,article_id,event_time\n"


@pytest.fixture(scope="module")
def shared():
    return Desk()


@pytest.fixture
def ws(shared):
    w = shared.workspace()
    yield w
    w.close()


def tiny(shared, events, signups=(), revenue=()):
    """A warehouse with only the given rows."""
    w = shared.workspace(empty=True)
    w.seed(events, signups, revenue)
    return w


def days(plan, model):
    return [s["day"] for s in plan["steps"] if s["model"] == model]


def views(csv, unit="usd"):
    return {"kind": "page_views", "csv": HEAD + csv, "unit": unit}


def test_a_late_view_joins_two_sessions_across_midnight(shared):
    # 23:20 and 00:10 are 50 minutes apart: two sessions, one on each day. A late view at 23:45 is within
    # 30 minutes of both, so one session is left and the second day loses its own.
    w = tiny(shared, [("e1", "v1", "a01", "2026-09-10 23:20:00"), ("e2", "v1", "a02", "2026-09-11 00:10:00")])
    assert w.rows("live.sessions", "day, views") == [("2026-09-10", 1), ("2026-09-11", 1)]
    plan = w.plan(views("e3,v1,a01,2026-09-10 23:45:00"))
    assert days(plan, "sessions") == ["2026-09-10", "2026-09-11"]
    assert days(plan, "ad_revenue") == ["2026-09-10"]
    w.run()
    assert w.rows("stage.sessions", "day, views") == [("2026-09-10", 3)]
    assert w.prove()["plan"]["wrong_rows"] == 0


def test_a_late_view_moves_the_credit_for_a_later_signup(shared):
    # The signup on the 15th was credited to a02, read on the 10th. The late view of a03 on the 12th is newer.
    # The signup on the 20th is more than 7 days after it and keeps no credit.
    w = tiny(
        shared,
        [("e1", "v1", "a02", "2026-09-10 08:00:00")],
        [("s1", "v1", "2026-09-15 09:00:00"), ("s2", "v1", "2026-09-20 09:00:00")],
    )
    plan = w.plan(views("e2,v1,a03,2026-09-12 08:00:00"))
    assert days(plan, "signup_credit") == ["2026-09-15"]
    assert days(plan, "article_day") == ["2026-09-12", "2026-09-15"]
    w.run()
    assert w.rows("stage.signup_credit", "signup_id, article_id") == [("s1", "a03"), ("s2", None)]


def test_exactly_seven_days_still_counts_and_one_second_more_does_not(shared):
    w = tiny(shared, [], [("s1", "v1", "2026-09-15 09:00:00"), ("s2", "v2", "2026-09-15 09:00:01")])
    plan = w.plan(views("e1,v1,a01,2026-09-08 09:00:00\ne2,v2,a01,2026-09-08 09:00:00"))
    assert days(plan, "signup_credit") == ["2026-09-15"]
    w.run()
    assert w.rows("stage.signup_credit", "signup_id, article_id") == [("s1", "a01"), ("s2", None)]


def test_restated_revenue_is_split_by_views_and_touches_no_sessions(shared):
    # 3 of 4 views on a01: 80 dollars become 60 and 20, and 100 become 75 and 25.
    w = tiny(
        shared,
        [(f"e{i}", f"v{i}", "a01" if i < 3 else "a02", "2026-09-10 08:00:00") for i in range(4)],
        revenue=[("Brightlane", "2026-09-10", 80)],
    )
    assert w.rows("live.article_day", "article_id, cast(ad_revenue as double)") == [("a01", 60.0), ("a02", 20.0)]
    plan = w.plan({"kind": "ad_revenue", "csv": "network,day,revenue\nBrightlane,2026-09-10,100\n", "unit": "usd"})
    assert days(plan, "sessions") == [] and days(plan, "signup_credit") == []
    assert days(plan, "ad_revenue") == ["2026-09-10"]
    w.run()
    assert w.rows("stage.article_day", "article_id, cast(ad_revenue as double)") == [("a01", 75.0), ("a02", 25.0)]


def test_the_same_file_twice_changes_nothing(ws):
    late = data.samples()[0]
    ws.plan(late)
    ws.run()
    ws.prove()
    ws.publish()
    before = ws.rows("live.article_day", "*")
    again = ws.plan(late)
    assert again["steps"] == []
    assert again["check"]["new"] == 0 and again["check"]["known"] > 300
    assert ws.rows("live.article_day", "*") == before


def test_a_corrected_view_rebuilds_its_old_and_its_new_day(shared):
    w = tiny(shared, [("e1", "v1", "a01", "2026-09-10 08:00:00")])
    plan = w.plan(views("e1,v1,a01,2026-09-13 08:00:00"))
    assert plan["check"]["changed"] == 1
    assert days(plan, "sessions") == ["2026-09-10", "2026-09-13"]
    w.run()
    assert w.rows("stage.article_day", "day, views") == [("2026-09-13", 1)]
    assert w.prove()["plan"]["wrong_rows"] == 0


@pytest.mark.parametrize("step", [1, 2, 7])
def test_a_crash_keeps_the_report_and_the_resume_does_not_double(ws, step):
    plan = ws.plan(data.samples()[0])
    live = ws.rows("live.article_day", "*")
    with pytest.raises(SimulatedCrash):
        ws.run(crash_at=step)
    assert len(ws.done()) == step - 1
    model, day = plan["steps"][step - 1]["model"], plan["steps"][step - 1]["day"]
    # The step that crashed had deleted and written its day already. All of it must be undone.
    assert ws.rows(f"stage.{model}", "*", day) == ws.rows(f"live.{model}", "*", day)
    assert ws.rows("live.article_day", "*") == live
    result = ws.run()
    assert result["ran"] == len(plan["steps"]) - (step - 1)
    assert ws.prove()["plan"]["wrong_rows"] == 0


def test_the_three_day_habit_misses_what_the_plan_fixes(ws):
    ws.plan(data.samples()[0])
    ws.run()
    p = ws.prove()
    assert p["plan"]["wrong_rows"] == 0
    assert p["habit"]["wrong_rows"] > 0
    assert p["plan"]["steps"] < p["full"]["steps"] / 2


def test_nothing_is_published_without_the_proof(ws):
    ws.plan(data.samples()[0])
    with pytest.raises(contract.DeskError):
        ws.publish()
    ws.run()
    with pytest.raises(contract.DeskError):
        ws.publish()
    ws.prove()
    ws.con.execute(f"update {ws.db}.stage.article_day set views = views + 1 where day = '2026-09-20'")
    assert ws.prove()["plan"]["wrong_rows"] > 0
    with pytest.raises(contract.DeskError):
        ws.publish()


def random_file(rng):
    rows, start = [], dt.datetime(2026, 8, 31)
    for i in range(rng.randint(1, 25)):
        known = rng.random() < 0.3
        event = f"p{rng.randint(1, 5000):06d}" if known else f"x{i}"
        moment = start + dt.timedelta(seconds=rng.randint(0, 35 * 86400 - 1))
        rows.append(f"{event},v{rng.randint(1, 400):04d},a{rng.randint(1, 20):02d},{moment}")
        for k in range(rng.choice([0, 0, 0, 90])):  # some visitors read on for days without a pause
            moment += dt.timedelta(minutes=29)
            if moment < start + dt.timedelta(days=35):
                rows.append(f"{event}-{k},v0007,a01,{moment}")
    return views("\n".join(rows))


@pytest.mark.parametrize("seed", range(12))
def test_random_files_end_like_a_full_rebuild(ws, seed):
    plan = ws.plan(random_file(random.Random(seed)))
    ws.run()
    assert plan["steps"]
    assert ws.prove()["plan"] == {"steps": len(plan["steps"]), "wrong_rows": 0, "wrong_days": []}


def test_every_step_in_the_plan_was_needed(ws):
    """The plan is exact: a rebuilt session or credit day really changes."""
    plan = ws.plan(data.samples()[0])
    ws.run()
    for s in plan["steps"]:
        if s["model"] in ("sessions", "signup_credit"):
            table = s["model"]
            assert ws.rows(f"stage.{table}", "*", s["day"]) != ws.rows(f"live.{table}", "*", s["day"]), s


def test_a_correction_that_changes_no_table_can_still_be_published(shared):
    # The view in the middle of a session moves by a minute. No table changes, but the raw row must.
    w = tiny(shared, [(f"e{i}", "v1", "a01", f"2026-09-10 08:0{i}:00") for i in (1, 3, 5)])
    plan = w.plan(views("e3,v1,a01,2026-09-10 08:04:00"))
    assert plan["steps"] == [] and plan["check"]["changed"] == 1
    w.run()
    assert w.prove()["plan"]["wrong_rows"] == 0
    assert w.publish() == {"published": 0}
    assert ("e3", "2026-09-10 08:04:00") in w.rows("raw.page_views", "event_id, cast(event_time as varchar)")
