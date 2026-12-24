"""Hours and plans worked out by hand on logs of a few lines."""
import itertools
import json
import random
from datetime import UTC, datetime, timedelta

import pytest

from fieldwatch.faults import find_faults
from fieldwatch.log import ReaderError, read_log, watching
from fieldwatch.plan import Engineer, Planned, best_plan, compare, done_hour, evaluate, ticket_order

START = datetime(2026, 11, 30, 8, tzinfo=UTC)  # a Monday, a week before the plan starts


def line(hour, site="s1", **change):
    base = {"ts": (START + timedelta(hours=hour)).isoformat().replace("+00:00", "Z"), "site": site, "customer": "Oak", "region": "us-east-1",
            "agent": "4.11.2", "cams": 10, "fps_want": 10, "fps_got": 10.0, "changed_pct": 60, "events": 3, "rejected": 0, "queued": 0,
            "buffer_gb": 1.0, "buffer_max_gb": 100, "clock_ms": 20, "cert_days": 200, "gpu_c": 65}
    return json.dumps(base | change)


def log(*lines):
    return read_log("\n".join(lines))


def week(site="s1", hours=168, **change):
    return [line(h, site, **change) for h in range(hours)]


def broken(site="s1", since=144, hours=168, **change):
    """Healthy until `since`, then changed."""
    return [line(h, site, **(change if h >= since else {})) for h in range(hours)]


# What an hour is worth

@pytest.mark.parametrize("change, share", [
    ({}, 1.0),
    ({"fps_got": 8.0}, 1.0),  # 80% of the frames still counts as watching
    ({"fps_got": 4.0}, 0.4),
    ({"fps_got": 0.0}, 0.0),
    ({"changed_pct": 0}, 0.0),  # full speed on a frozen picture
    ({"clock_ms": 9000, "events": 4, "rejected": 4}, 0.0),  # the cloud refuses what comes from another time
    ({"queued": 900}, 1.0),  # late, not lost
    ({"buffer_gb": 100, "queued": 9000}, 0.0),  # nowhere left to keep it
])
def test_share_of_an_hour_that_was_watched(change, share):
    site = log(line(0, **change)).sites["s1"]
    assert watching(site.last) == pytest.approx(share)


def test_a_missing_hour_is_unknown_and_counts_as_not_watched():
    site = log(line(0), line(1), line(4)).sites["s1"]
    # Five hours, two of them silent.
    assert site.hours == 5 and site.silent == 2
    assert site.watched == pytest.approx(3 / 5)


# Which fault it is

def test_a_release_is_blamed_only_when_its_sites_fail_and_others_do_not():
    bad = [x for s in ("s1", "s2", "s3") for x in broken(s, agent="4.12.0", fps_got=0.0)]
    faults = find_faults(log(*bad, *week("s4")))
    assert [(f.kind, sorted(f.sites)) for f in faults] == [("release", ["s1", "s2", "s3"])]
    # The same silence on one site with the old agent is a fault of that site.
    assert [f.kind for f in find_faults(log(*broken("s1", fps_got=0.0), *week("s4")))] == ["stopped"]


def test_the_hour_a_buffer_is_full_comes_from_its_growth():
    # 1 GB more each hour for 24 hours: 1 + 24 = 25 of 100 GB at the last line, so 75 hours are left.
    rows = [line(h, queued=max(0, h - 143) * 10, buffer_gb=1 + max(0, h - 143)) for h in range(168)]
    (fault,) = find_faults(log(*rows))
    assert fault.kind == "uplink"
    assert fault.sites["s1"].starts == pytest.approx(75, abs=1)
    assert fault.sites["s1"].lost == 1.0


def test_a_certificate_is_a_fault_before_anything_breaks():
    (fault,) = find_faults(log(*week(cert_days=3)))
    assert fault.kind == "certificate"
    assert fault.sites["s1"].starts == 72
    assert find_faults(log(*week(cert_days=9))) == []


def test_heat_counts_the_average_of_the_last_day():
    rows = [line(h, gpu_c=93 if h >= 144 and h % 2 else 70, fps_got=4.0 if h >= 144 and h % 2 else 10.0) for h in range(168)]
    (fault,) = find_faults(log(*rows))
    assert fault.kind == "heat"
    # Every second hour at 40%: 30% is lost.
    assert fault.sites["s1"].lost == pytest.approx(0.3)


# What the week looks like

def test_half_days_end_at_noon_and_at_five():
    assert [done_hour(n) for n in (1, 2, 3, 10)] == [4, 9, 28, 105]


def two_faults():
    """s1 has 10 cameras and stopped now. s2 has 30 and its certificate ends in 3 days."""
    return log(*broken("s1", fps_got=0.0), *week("s2", cert_days=3, cams=30, customer="Elm"))


ANN = Engineer("Ann", "US", {"edge", "cloud", "network"}, 5)


def test_a_plan_counts_the_camera_hours_until_each_fix():
    data = two_faults()
    faults = {f.kind: f for f in find_faults(data)}
    # Stopped takes one day: done Monday 17:00, 9 hours of 10 cameras. The certificate takes one day more and is in time.
    plan = evaluate(data, list(faults.values()), {"Ann": ["stopped:s1", "certificate:us-east-1"]}, [ANN], [], 98.0)
    assert plan.lost == pytest.approx(90)
    # Never fixed: 168 hours of 10 cameras, and 96 hours of 30.
    nothing = evaluate(data, list(faults.values()), {}, [ANN], [], 98.0)
    assert nothing.lost == pytest.approx(1680 + 2880)


def test_two_faults_on_one_site_are_not_counted_twice():
    data = log(*broken("s1", fps_got=0.0, cert_days=3))
    faults = find_faults(data)
    assert {f.kind for f in faults} == {"stopped", "certificate"}
    assert evaluate(data, faults, {}, [ANN], [], 98.0).lost == pytest.approx(1680)


def test_the_best_plan_beats_the_order_of_the_tickets():
    # An old ticket for 2 cameras that needs 3 days of the network engineer, and a certificate for 30 cameras that ends in 1 day.
    old = [line(h, "s1", cams=2, queued=h * 5, buffer_gb=min(100, h * 2.0)) for h in range(168)]
    data = log(*old, *week("s2", cert_days=1, cams=30, customer="Elm"))
    faults = find_faults(data)
    one = [Engineer("Ann", "US", {"edge", "cloud", "network"}, 5)]
    best, tickets = best_plan(data, faults, one, [], 98.0), ticket_order(data, faults, one, [], 98.0)
    assert best.work["Ann"][0].fault.startswith("certificate")
    assert best.lost < tickets.lost


def test_eu_pictures_stay_with_an_engineer_in_the_eu():
    data = log(*broken("s1", changed_pct=0, region="eu-west-1"))
    faults = find_faults(data)
    assert faults[0].kind == "frozen" and faults[0].needs_eu
    us = best_plan(data, faults, [ANN], [], 98.0)
    assert us.work["Ann"] == [] and "EU" in us.left[faults[0].id]
    eu = best_plan(data, faults, [ANN, Engineer("Ida", "EU", {"edge"}, 5)], [], 98.0)
    assert [w.fault for w in eu.work["Ida"]] == [faults[0].id]


def test_planned_work_with_a_date_is_kept_and_the_rest_gives_way():
    data = two_faults()
    faults = find_faults(data)
    planned = [Planned("Audit evidence", "Ann", 2, fixed=True), Planned("Module split", "Ann", 3, fixed=False)]
    plan = best_plan(data, faults, [ANN], planned, 98.0)
    # 5 days: 2 for the audit, 2 for the two fixes, so 1 of the 3 days of the split is left.
    assert plan.stopped == {"Module split": 2.0}
    assert sum(w.days for w in plan.work["Ann"]) == 2


def test_a_fault_that_does_not_fit_is_named_with_the_reason():
    data = two_faults()
    plan = best_plan(data, find_faults(data), [Engineer("Ann", "US", {"edge", "cloud", "network"}, 1)], [], 98.0)
    assert len(plan.left) == 1 and "days" in next(iter(plan.left.values()))


def test_a_promise_breaks_when_the_month_cannot_reach_it_any_more():
    data = log(*broken("s1", fps_got=0.0))
    faults = find_faults(data)
    # Last week 24 of 168 hours were lost. Both weeks together: 336 hours. Fixed after 9 hours: 33 of 336 lost, 90.2% watched.
    fixed = evaluate(data, faults, {"Ann": ["stopped:s1"]}, [ANN], [], 90.0)
    assert fixed.customers["Oak"].watched == pytest.approx(100 * (1 - 33 / 336))
    assert not fixed.customers["Oak"].broken
    assert evaluate(data, faults, {}, [ANN], [], 90.0).customers["Oak"].broken


# What readers paste

@pytest.mark.parametrize("text, says", [
    ("", "at least one line"),
    ("nonsense", "Line 1"),
    ('{"ts": "2026-11-30T08:00:00Z"}', "Line 1: site is missing"),
    (line(0).replace('"cams": 10', '"cams": -1'), "cams"),
    (line(0).replace('"cams": 10', '"cams": "x"'), "cams"),
    (line(0).replace("2026-11-30T08:00:00Z", "yesterday"), "ts"),
    (line(0) + "\n" + line(24 * 40), "31 days"),
])
def test_a_bad_log_is_refused_with_the_line(text, says):
    with pytest.raises(ReaderError, match=says):
        read_log(text)


def test_dated_work_without_its_owner_is_called_out():
    data = two_faults()
    planned = [Planned("Audit evidence", "Ann", 2, fixed=True), Planned("Old idea", "Zoe", 1, fixed=False)]
    plan = best_plan(data, find_faults(data), [Engineer("Ann", "US", {"edge", "cloud", "network"}, 1)], planned, 98.0)
    assert plan.at_risk == {"Audit evidence": 1.0}
    assert plan.stopped == {"Old idea": 1.0}


def test_why_the_plan_is_better_than_the_tickets():
    old = [line(h, "s1", cams=2, queued=h * 5, buffer_gb=min(100, h * 2.0)) for h in range(168)]
    data = log(*old, *week("s2", cert_days=1, cams=30, customer="Elm"))
    faults = find_faults(data)
    best, tickets = best_plan(data, faults, [ANN], [], 98.0), ticket_order(data, faults, [ANN], [], 98.0)
    reasons = compare(data, faults, best, tickets)
    # Certificate first: done after 9 hours, before it ends at 24. By ticket it is done after 33: 9 hours of 30 cameras.
    assert reasons[0] == {"fault": "certificate:us-east-1", "back": 9, "instead": 33, "saved": 270}
    assert reasons[1]["saved"] < 0
    assert sum(r["saved"] for r in reasons) == pytest.approx(tickets.lost - best.lost)


def brute_force(data, faults, team, planned, target, first):
    """Every way to hand out the repairs, in every order, with any of them left out."""
    room = {e.name: int(e.days * 2) - sum(int(p.days * 2) for p in planned if p.owner == e.name and p.fixed) for e in team}
    found = []
    for owners in itertools.product([None, *team], repeat=len(faults)):
        if any(e and (f.skill not in e.skills or f.needs_eu and e.place != "EU") for f, e in zip(faults, owners, strict=True)):
            continue
        mine = {e.name: [f for f, o in zip(faults, owners, strict=True) if o is e] for e in team}
        if any(sum(f.days * 2 for f in fs) > room[n] for n, fs in mine.items()):
            continue
        for orders in itertools.product(*(itertools.permutations(fs) for fs in mine.values())):
            plan = evaluate(data, faults, {n: [f.id for f in fs] for n, fs in zip(mine, orders, strict=True)}, team, planned, target)
            found.append((plan.broken, round(plan.lost, 3)) if first == "promises" else (round(plan.lost, 3), plan.broken))
    return min(found)


@pytest.mark.parametrize("seed", range(12))
def test_the_search_finds_what_brute_force_finds(seed):
    draw = random.Random(seed)
    wrong = [{"fps_got": 0}, {"changed_pct": 0}, {"clock_ms": 9e6, "events": 5, "rejected": 5}, {"gpu_c": 95, "fps_got": 5}, {"cert_days": 2}]
    lines = []
    for i in range(6):
        change = {k: v for w in draw.sample(wrong, draw.choice([1, 1, 2])) for k, v in w.items()}
        lines += broken(f"s{i}", since=draw.randrange(100, 160), cams=draw.randrange(2, 40), customer=draw.choice(["Oak", "Elm", "Fir"]),
                        region=draw.choice(["eu-west-1", "us-east-1"]), **change)
    data = log(*lines)
    faults = find_faults(data)[:4]
    team = [Engineer("Ann", "US", {"edge", "cloud"}, draw.choice([1, 2, 5])), Engineer("Ida", "EU", {"edge", "network"}, draw.choice([1, 3]))]
    planned = [Planned("Audit", "Ann", 1, True)]
    for first in ("promises", "hours"):
        plan = best_plan(data, faults, team, planned, 88.0, first)
        assert plan.proven
        got = (plan.broken, round(plan.lost, 3)) if first == "promises" else (round(plan.lost, 3), plan.broken)
        assert got == pytest.approx(brute_force(data, faults, team, planned, 88.0, first))


def test_a_search_that_is_cut_short_says_so():
    data = two_faults()
    assert not best_plan(data, find_faults(data), [ANN], [], 98.0, max_steps=1).proven


# Causes that are easy to name wrongly

def test_slow_frames_on_a_cool_box_are_not_called_a_stopped_model():
    (fault,) = find_faults(log(*broken("s1", fps_got=6.0), *week("s2")))
    assert fault.kind == "slow"
    assert fault.sites["s1"].lost == pytest.approx(0.4)


def test_a_dead_box_still_needs_its_new_certificate():
    # Its last line, 24 hours before the end, said 3 days. 2 days are left now.
    faults = {f.kind: f for f in find_faults(log(*week("s1", hours=144, cert_days=3), *week("s2")))}
    assert set(faults) == {"silent", "certificate"}
    assert faults["certificate"].sites["s1"].starts == 48


def test_a_release_that_ran_well_is_not_blamed_when_nothing_else_is_there_to_compare():
    faults = find_faults(log(*broken("s1", fps_got=0.0), *broken("s2", fps_got=0.0)))
    assert [f.kind for f in faults] == ["stopped", "stopped"]
    new = find_faults(log(*(x for s in ("s1", "s2") for x in broken(s, fps_got=0.0, agent="4.12.0"))))
    assert [f.kind for f in new] == ["release"]


def test_a_wrong_clock_that_costs_no_event_is_no_repair():
    assert find_faults(log(*broken("s1", clock_ms=9000, events=4, rejected=0))) == []


def test_reasons_add_up_when_one_site_has_two_faults():
    data = log(*broken("s1", fps_got=0.0, cert_days=1), *broken("s2", changed_pct=0, cams=30, customer="Elm"))
    faults = find_faults(data)
    ids = {f.kind: f.id for f in faults}
    one = evaluate(data, faults, {"Ann": [ids["frozen"], ids["stopped"], ids["certificate"]]}, [ANN], [], 98.0)
    other = evaluate(data, faults, {"Ann": [ids["certificate"], ids["stopped"], ids["frozen"]]}, [ANN], [], 98.0)
    assert sum(r["saved"] for r in compare(data, faults, one, other)) == pytest.approx(other.lost - one.lost)
