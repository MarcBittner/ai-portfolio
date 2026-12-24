"""The sample window, worked out by hand, then small cases for order, time and recovery."""

import itertools

from helpers import change, chg, deployment, docs, edit, node, pdb, plan, rc, sample, upgrade, ws

from windowdesk.planner import assess, breaks, lay_out, recover
from windowdesk.world import World


def plan_of(space, **kw):
    return assess(space, **kw)["plan"]


def ids(steps):
    return [s["id"] for s in steps]


def rules(space):
    return {s["id"]: [f["rule"] for f in s["findings"]] for s in assess(space)["queue"]}


def test_sample_queue_goes_wrong_five_times():
    # 301 drains while payments has 2 of 2 protected; 303 takes the column 4.11 needs to come back;
    # 304 ships v1beta3 to 1.32; 306 needs 17600m of 15680m; 307 deletes a queue invoice-worker reads.
    assert rules(sample()) == {
        "CHG-301": ["drain"], "CHG-302": [], "CHG-303": ["lock"], "CHG-304": ["api"], "CHG-305": [],
        "CHG-306": ["capacity"], "CHG-307": ["missing"], "CHG-308": ["stale"]}
    assert assess(sample())["queue_breaks"] == 5


def test_sample_safe_plan():
    p = plan_of(sample())
    # AKS lane: 25 + 15 + 10 + (75 + 10 to plan again) = 135, plus 40 to recover = 175 of 240.
    assert ids(p["go"]) == ["CHG-302", "CHG-304", "CHG-306", "CHG-308", "CHG-301"]
    last = p["go"][-1]
    assert last["id"] == "CHG-301" and (last["start"], last["end"], last["safe_until"]) == (50, 135, 175)
    assert {a["id"] for a in last["after"]} == {"CHG-302", "CHG-304", "CHG-308"}
    held = {h["id"]: h for h in p["hold"]}
    assert set(held) == {"CHG-303", "CHG-305", "CHG-307"}
    assert held["CHG-303"]["reasons"][0]["finding"]["rule"] == "lock" and held["CHG-303"]["next"]["clear"]
    assert held["CHG-305"]["reasons"][0]["finding"]["rule"] == "capacity" and not held["CHG-305"]["next"]["clear"]
    assert held["CHG-307"]["reasons"][0]["finding"]["rule"] == "missing" and not held["CHG-307"]["next"]["clear"]


def test_capacity_numbers_on_the_page():
    detail = next(s for s in assess(sample())["queue"] if s["id"] == "CHG-306")["findings"][0]["detail"]
    assert "17.6" in detail and "15.68" in detail


def test_priority_decides_which_of_two_rivals_goes():
    space = sample()
    change(space, "CHG-305")["priority"] = "must"
    change(space, "CHG-306")["priority"] = "could"
    p = plan_of(space)
    assert "CHG-305" in ids(p["go"]) and "CHG-306" in ids(p["hold"])


def test_shorter_window_drops_the_lower_priority_work_first():
    space = sample()
    # 302, 304 and 301 in a row with the recovery time of 301: 25 + 15 + 75 + 40 = 155. Without 304 it is 140,
    # and the log setting can use the time kept for that recovery once the upgrade has gone well.
    space["window"]["minutes"] = 155
    assert len(plan_of(space)["go"]) == 5
    space["window"]["minutes"] = 154
    p = plan_of(space)
    assert ids(p["go"]) == ["CHG-302", "CHG-306", "CHG-301", "CHG-308"] and "CHG-304" in ids(p["hold"])
    held = next(h for h in p["hold"] if h["id"] == "CHG-304")
    assert {r["finding"]["rule"] for r in held["reasons"]} == {"api", "late"}
    assert not held["next"]["clear"]  # after tonight the cluster no longer serves v1beta3
    assert "Change the manifest" in held["next"]["text"] and "before" not in held["next"]["text"]


def test_giving_up_the_way_back_lets_the_column_go():
    space = sample()
    space["window"]["keep_way_back"] = False
    order = ids(plan_of(space)["go"])
    assert order.index("CHG-303") > order.index("CHG-302")


def test_editing_the_manifest_frees_the_collector():
    space = sample()
    edit(space, "CHG-304", "v1beta3", "v1")
    assert rules(space)["CHG-304"] == []


def test_failed_payments_release_also_calls_off_the_upgrade():
    out = recover(sample(), ["CHG-306"], "CHG-302", clock=25)
    assert out["possible"] and [u["id"] for u in out["undo"]] == ["CHG-302"]
    assert out["applied"] == ["CHG-306"] and out["clock"] == 40
    p = assess(sample(), applied=out["applied"], clock=out["clock"], out=["CHG-302"])["plan"]
    assert set(ids(p["go"])) == {"CHG-304", "CHG-308"}
    held = {h["id"]: h for h in p["hold"]}
    assert held["CHG-301"]["reasons"][0]["finding"]["rule"] == "drain"
    assert "CHG-302" in held


def test_failed_upgrade_has_no_way_back():
    out = recover(sample(), ["CHG-302", "CHG-304", "CHG-306", "CHG-308"], "CHG-301", clock=135)
    assert not out["possible"] and "1.32" in out["why"] and out["undo"] == []


def test_unwinding_takes_the_dependent_release_down_first():
    made = plan(rc("aws_sns_topic_policy.p", None, {"name": "new-events"}, ("create",)))
    space = ws(docs(node("n1"), deployment("web")), chg("tf", made), chg("app", deployment("web", env="new-events")))
    out = recover(space, ["app"], "tf", clock=20)
    assert [u["id"] for u in out["undo"]] == ["app", "tf"] and out["clock"] == 30


def test_column_already_dropped_means_forward_only():
    space = ws(docs(node("n1"), deployment("web", columns="pay.ref")), chg("app", deployment("web", columns="pay.token")),
               chg("db", "ALTER TABLE pay DROP COLUMN ref;"), keep=False)
    assert assess(space)["plan"]["go"][-1]["id"] == "db"
    out = recover(space, ["db"], "app", clock=10)
    assert not out["possible"] and "pay.ref" in out["why"]


def test_undoing_an_old_manifest_needs_an_api_the_cluster_still_serves():
    old, new = pdb("web", "minAvailable: 1", "policy/v1beta1"), pdb("web", "minAvailable: 1")
    space = ws(docs(node("n1"), deployment("web"), old), chg("app", new), chg("up", upgrade("1.24", "1.25")), version="1.24")
    assert ids(assess(space)["plan"]["hold"]) == ["up"] or ids(assess(space)["plan"]["go"]) == ["up", "app"]
    assert not recover(space, ["up"], "app", clock=5)["possible"]


def test_last_safe_start_and_one_engineer():
    space = ws(node("n1"), chg("a", deployment("a"), minutes=30, undo_minutes=20),
               chg("b", deployment("b"), cluster="k2", minutes=30, undo_minutes=20), minutes=80, clouds={"k2": node("m1")})
    assert [s["start"] for s in plan_of(space)["go"]] == [0, 0]
    space["window"]["engineers"] = 1
    assert [s["start"] for s in plan_of(space)["go"]] == [0, 30]  # 30 + 30 + 20 = 80
    space["window"]["minutes"] = 79
    p = plan_of(space)
    assert ids(p["go"]) == ["a"] and p["hold"][0]["reasons"][0]["finding"]["rule"] == "late"


def test_the_plan_replays_without_a_break():
    space = sample()
    order = ids(plan_of(space)["go"])
    space["changes"] = [change(space, i) for i in order]
    assert assess(space)["queue_breaks"] == 0


def test_empty_queue_and_ten_independent_changes():
    assert plan_of(ws(node("n1")))["go"] == []
    many = [chg(f"c{i}", deployment(f"svc{i}"), cluster="k" if i % 2 else "k2") for i in range(10)]
    assert len(plan_of(ws(node("n1"), *many, clouds={"k2": node("m1")}))["go"]) == 10


def test_search_agrees_with_trying_every_order():
    space = sample()
    space["window"]["minutes"] = 100
    space["changes"] = [c for c in space["changes"] if c["id"] in ("CHG-302", "CHG-304", "CHG-305", "CHG-306", "CHG-308")]
    for clock in (0, 45, 70):
        world, fits = World(space), []
        for size in range(6):
            for order in itertools.permutations(range(5), size):
                steps, applied = lay_out(world, 0, clock, order), 0
                safe = all(s["safe_until"] <= 100 for s in steps)
                for i in order:
                    safe = safe and not breaks(world, applied, i)
                    applied |= 1 << i
                if safe:
                    score = [sum(world.changes[i]["priority"] == r for i in order) for r in ("must", "should", "could")]
                    fits.append((score, -max([s["end"] for s in steps], default=clock)))
        go = plan_of(space, clock=clock)["go"]
        score = [sum(change(space, s["id"])["priority"] == r for s in go) for r in ("must", "should", "could")]
        assert (score, -max([s["end"] for s in go], default=clock)) == max(fits)


def test_stuck_upgrade_keeps_what_its_repair_needs():
    # Taking payments back would restore the 2 of 2 budget, and the repair still has nodes to drain.
    others = recover(sample(), ["CHG-302", "CHG-304", "CHG-306", "CHG-308"], "CHG-301", clock=135)["others"]
    assert {o["id"]: o["way_back"] for o in others} == {
        "CHG-302": False, "CHG-304": True, "CHG-306": True, "CHG-308": True}
