"""Worked by hand. 1,000 people: 100 on the old app, 900 on the new one. The old app went 400, 200, 100,
so it halves each week: 100, 50, 25, 12.5 over the four weeks planned. The limit is 2% = 20 people."""
import pytest

from releaseplan.models import Plan
from releaseplan.planner import advise, options


def plan(**kw):
    change = {
        "id": "a", "title": "A", "endpoint": "GET /x", "before": {"v": 1}, "after": {"v": "1"},
        "value_per_week": 1000, "loss_per_user_week": 2, "work": {}, "keep_old": {"backend": 1}, "carry_days": 0.2,
        "patch_days": 1,
    } | kw.pop("change", {})
    base = {
        "week_of": "2026-01-05", "weeks": 4, "limit_pct": 2, "patch_reach_pct": 90, "day_cost": 500,
        "app_value_per_user_week": 5, "quit_pct": 50,
        "free_days": {"backend": 5, "mobile": 5, "web": 5},
        "builds": [
            {"name": "iOS 1.0", "platform": "iOS", "version": "1.0", "runtime": "r1", "stuck": 0,
             "users": [400, 200, 100], "reads": {"GET /x": {"v": "number"}}},
            {"name": "iOS 2.0", "platform": "iOS", "version": "2.0", "runtime": "r2", "stuck": 0,
             "users": [600, 800, 900], "reads": {"GET /x": {"v": "any"}}},
        ],
        "changes": [change],
    }
    return Plan.model_validate(base | kw)


def by_kind(p):
    return {o["kind"]: o for o in options(p, p.changes[0])}


def test_each_way_out_costs_what_the_hand_sum_says():
    o = by_kind(plan())
    assert (o["ship"]["harm"], o["ship"]["feasible"]) == (pytest.approx(187.5 * 2), False)
    assert o["keep"]["score"] == pytest.approx(4000 - 12.5 * 2 - 500 - 3 * 0.2 * 500)
    assert o["keep"]["until_week"] == 3
    assert o["patch"]["score"] == pytest.approx(4000 - 18.75 * 2 - 500)
    assert o["wait"]["until_week"] == 3
    assert o["wait"]["score"] == pytest.approx(1000 - 12.5 * 2)
    assert o["drop"]["score"] == 0


def test_the_best_one_inside_the_limit_wins():
    r = advise(plan())
    assert r["decisions"][0]["kind"] == "patch" and r["score"] == pytest.approx(3462.5)
    assert r["broken_pct_peak"] == pytest.approx(1.0)
    assert r["as_asked"]["broken_pct_peak"] == pytest.approx(10.0)


def test_no_mobile_days_moves_the_work_to_the_backend_then_to_waiting():
    assert advise(plan(free_days={"backend": 5, "mobile": 0, "web": 0}))["decisions"][0]["kind"] == "keep"
    r = advise(plan(free_days={"backend": 0, "mobile": 0, "web": 0}))
    assert r["decisions"][0]["kind"] == "wait"
    assert "mobile" in r["decisions"][0]["blocked_by"]


def test_a_looser_limit_lets_it_ship_as_it_is():
    r = advise(plan(limit_pct=10))
    # Shipping saves 500 of patch work but costs 337.50 more in lost screens.
    assert r["decisions"][0]["kind"] == "ship" and r["score"] == pytest.approx(3625)


def test_phones_that_cannot_update_never_leave():
    p = plan()
    p.builds[0].stuck = 50
    o = by_kind(p)
    # 350, 150, 50 above the floor: factor 200/500, so 50 + 50 x 0.4^w stays above 20 people for good.
    assert not o["wait"]["feasible"]
    assert o["keep"]["until_week"] is None


def test_an_app_without_a_patch_channel_cannot_be_patched():
    p = plan()
    p.builds[0].runtime = ""
    assert not by_kind(p)["patch"]["feasible"]


def test_two_changes_share_one_teams_days_and_the_dearer_one_gets_them():
    p = plan(free_days={"backend": 0, "mobile": 1, "web": 0})
    b = p.changes[0].model_copy(update={"id": "b", "title": "B", "value_per_week": 3000})
    p.changes.append(b)
    r = advise(p)
    assert {d["id"]: d["kind"] for d in r["decisions"]} == {"a": "wait", "b": "patch"}


def test_two_changes_on_different_old_apps_add_up_against_the_limit():
    p = plan(limit_pct=1.5, free_days={"backend": 0, "mobile": 9, "web": 0})
    old = p.builds[0].model_copy(update={"name": "Android 1.0", "platform": "Android",
                                         "reads": {"GET /y": {"v": "number"}}})
    new = p.builds[1].model_copy(update={"name": "Android 2.0", "platform": "Android", "users": [100, 100, 100]})
    p.builds += [old, new]
    p.builds[1].users = [500, 700, 700]
    p.changes.append(p.changes[0].model_copy(update={"id": "b", "endpoint": "GET /y", "value_per_week": 900}))
    # Each patch leaves 10 of 1,000 behind. One fits under 15 people, two do not.
    r = advise(p)
    assert {d["id"]: d["kind"] for d in r["decisions"]} == {"a": "patch", "b": "wait"}
    assert r["broken_pct_peak"] <= 1.5


def test_a_patch_that_stalled_is_not_switched_on():
    p = plan()
    p.changes[0].patched_pct = 40
    r = advise(p)
    assert r["decisions"][0]["kind"] == "keep"
    p.changes[0].patched_pct = 85
    assert advise(p)["decisions"][0]["kind"] == "ship"
    p.changes[0].patched_pct = 80
    assert advise(p)["decisions"][0]["kind"] == "ship"
    p.changes[0].patched_pct = 79
    assert advise(p)["decisions"][0]["kind"] != "ship"


def test_a_choice_by_hand_is_kept_and_its_price_and_breach_are_shown():
    p = plan()
    p.changes[0].locked = "ship"
    r = advise(p)
    assert r["decisions"][0]["kind"] == "ship"
    assert any("10.0%" in v for v in r["violations"])
    p.changes[0].locked = "wait"
    r = advise(p)
    assert not r["violations"] and r["decisions"][0]["against_advice"] == pytest.approx(3462.5 - 975)


def test_forcing_everyone_to_update_is_priced_and_used_when_it_pays():
    r = advise(plan(quit_pct=10))
    wall = r["walls"][0]
    # 100 people meet the wall, 10 leave for good: 10 x 5 a week x 4 weeks, and 1% is inside the limit.
    assert wall["version"] == "2.0" and wall["blocked"] == 100 and wall["lost"] == pytest.approx(10)
    assert wall["score"] == pytest.approx(4000 - 200)
    assert r["wall"] == "2.0" and r["decisions"][0]["kind"] == "ship"
    # When half of them leave, 5% is over the limit.
    r = advise(plan(quit_pct=50))
    assert r["wall"] is None and not r["walls"][0]["feasible"]


def test_one_more_day_is_priced():
    r = advise(plan(free_days={"backend": 0, "mobile": 0, "web": 0}))
    more = {m["team"]: m for m in r["more_days"]}
    assert more["mobile"]["days"] == 1 and more["mobile"]["gain"] == pytest.approx(3462.5 - 975)
    assert more["mobile"]["moves"] == [{"title": "A", "from": "wait", "to": "patch"}]
    assert more["web"]["days"] is None


def test_more_room_never_makes_the_plan_worth_less():
    from releaseplan.sample import sample
    p = sample()
    last = None
    for limit in (0, 1, 2, 3, 5, 8, 12, 20):
        score = advise(p.model_copy(update={"limit_pct": limit}))["score"]
        assert last is None or score >= last - 1e-6, limit
        last = score
    for team in ("backend", "mobile"):
        last = None
        for days in range(8):
            score = advise(p.model_copy(update={"free_days": p.free_days | {team: days}}))["score"]
            assert last is None or score >= last - 1e-6, (team, days)
            last = score


def test_the_old_shape_is_kept_as_long_as_it_pays_and_not_only_as_long_as_it_must():
    p = plan(limit_pct=6)
    p.changes[0].loss_per_user_week = 20
    # Week 1 would be inside the limit. Each further week costs 100 of upkeep and spares 1,000, then 500, then 250.
    assert by_kind(p)["keep"]["until_week"] is None


def test_the_reach_a_patch_needs_before_the_server_changes():
    # 100 phones break and 20 may: 80 of them need the patch.
    d = advise(plan())["decisions"][0]
    assert d["needs_reach"] == 80
    assert {o["kind"]: o["verdict"] for o in d["options"]}["ship"].startswith("10.0%")


def test_an_option_that_lacks_days_says_which():
    d = advise(plan(free_days={"backend": 5, "mobile": 0.5, "web": 0}))["decisions"][0]
    assert d["kind"] == "keep"
    assert {o["kind"]: o["verdict"] for o in d["options"]}["patch"] == (
        "Needs 1 mobile day and 0.5 are left after the other changes.")


def test_a_costly_choice_by_hand_does_not_send_the_search_astray():
    import time

    from releaseplan.sample import sample
    p = sample()
    p.changes = [p.changes[i % 5].model_copy(update={"id": f"c{i}", "title": f"T{i}"}) for i in range(8)]
    # Worth the least, so it used to come last: every combination of the others was tried before it.
    p.changes[7] = p.changes[1].model_copy(update={
        "id": "c7", "locked": "keep", "value_per_week": 0, "keep_old": {"backend": 50, "web": 50, "mobile": 50}})
    start = time.perf_counter()
    r = advise(p)
    assert time.perf_counter() - start < 10
    assert r["decisions"][7]["kind"] == "keep" and any("backend" in v for v in r["violations"])


def test_an_option_that_only_fails_beside_the_others_reads_as_a_sentence_in_the_note():
    import datetime as dt

    from releaseplan.note import write_note
    p = plan(limit_pct=1.5, free_days={"backend": 0, "mobile": 9, "web": 0})
    old = p.builds[0].model_copy(update={"name": "Android 1.0", "platform": "Android",
                                         "reads": {"GET /y": {"v": "number"}}})
    new = p.builds[1].model_copy(update={"name": "Android 2.0", "platform": "Android", "users": [100, 100, 100]})
    p.builds += [old, new]
    p.builds[1].users = [500, 700, 700]
    p.changes.append(p.changes[0].model_copy(update={"id": "b", "endpoint": "GET /y", "value_per_week": 900}))
    text = write_note(advise(p), dt.date(2026, 1, 5))["text"]
    assert "but it would pass the limit together with the other changes." in text
