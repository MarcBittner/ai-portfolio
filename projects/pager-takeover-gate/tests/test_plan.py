from pagergate.plan import Roster, choose


def svc(name, tier=1, hours=5, nights=(), ready=True):
    return {"name": name, "tier": tier, "hours": hours, "nights": list(nights), "ready": ready}


# 91 days = 3 months. 4 people x 1 night a month = 12 nights allowed.
def plan(services, days=91, **kw):
    r = {"sre": 2, "borrowed": 2, "hours": 20, "nights_per_month": 1, "goal": "hours"}
    r.update(kw)
    return choose(services, Roster(**r), days)


def test_takes_the_set_that_frees_most_hours_within_the_limit():
    # 12+4 = 16, 12+9 = 21 is over 20, 9+4 = 13.
    p = plan([svc("a", hours=12), svc("b", hours=9), svc("c", hours=4)])
    assert p["take"] == ["a", "c"] and p["hours"] == 16
    assert "9 h" in p["left"]["b"] and "20" in p["left"]["b"]


def test_goal_resident_facing_first_prefers_tier_one():
    s = [svc("dev", tier=3, hours=18), svc("dose", tier=1, hours=6)]
    assert plan(s)["take"] == ["dev"]
    assert plan(s, goal="tier")["take"] == ["dose"]


def test_shared_nights_are_counted_once():
    ten = [f"n{i}" for i in range(10)]
    p = plan([svc("a", nights=ten), svc("b", nights=ten + ["x"])])
    assert p["allowed_nights"] == 12 and p["take"] == ["a", "b"] and p["nights"] == 11
    p = plan([svc("a", nights=ten), svc("b", nights=["x", "y", "z"], hours=4)])
    assert p["take"] == ["a"] and "13 nights" in p["left"]["b"]


def test_fewer_than_four_people_hold_only_the_business_hours_pager():
    p = plan([svc("a"), svc("dev", tier=3)], borrowed=1)
    assert p["take"] == ["dev"] and "1 week in 3" in p["left"]["a"]
    assert plan([svc("a"), svc("dev", tier=3)], borrowed=2)["take"] == ["a", "dev"]


def test_a_service_that_is_not_ready_is_never_taken():
    p = plan([svc("a", ready=False)])
    assert p["take"] == [] and "a" not in p["left"]


def test_nobody_in_the_rotation_takes_nothing():
    assert plan([svc("dev", tier=3)], sre=0, borrowed=0)["take"] == []


def test_says_which_repair_moves_the_plan_most():
    # Today: a (4 h). With b ready: b alone 18 h, since 22 is over 20. With c ready: a + c = 10 h. d adds no room.
    p = plan([svc("a", hours=4), svc("b", hours=18, ready=False), svc("c", hours=6, ready=False),
              svc("d", hours=30, ready=False)])
    assert [(n["name"], n["hours"], n["waits"]) for n in p["next"]] == [("b", 18, ["a"]), ("c", 10, [])]
