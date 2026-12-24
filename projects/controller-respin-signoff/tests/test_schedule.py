from respin.carry import Judge
from respin.files import load
from respin.schedule import book


def plan(files):
    rel = load(files)
    return book(rel, [c for c in Judge(rel).cells() if c.state in ("again", "missing")])


def spans(jobs):
    return {j.case: f"{j.start:%a %H:%M}-{j.end:%H:%M}" for j in jobs}


def case(name, area="app", minutes=60, more="", on="k-v"):
    return f"{name}: {{area: {area}, minutes: {minutes}, covers: [radio], runs_on: [{on}]{more}}}\n"


def test_one_unit_runs_one_test_at_a_time(small):
    jobs, left = plan(small(case("x", minutes=90) + case("y"), people="{Al: pilot, Bo: bench}"))
    assert sorted(spans(jobs).values()) == ["Mon 08:00-09:30", "Mon 09:30-10:30"] and not left


def test_flights_wait_for_flying_hours_a_pilot_and_a_vehicle(small):
    jobs, _ = plan(small(case("fly", "flight")))
    assert spans(jobs) == {"fly": "Mon 09:00-10:00"}
    assert plan(small(case("fly", "flight"), people="{Bo: bench}"))[1]
    assert plan(small(case("fly", "flight"), units="{K: 1}"))[1]


def test_two_controllers_share_the_only_vehicle(small):
    jobs, _ = plan(small(case("fly", "flight", on="k-v, k2-v"), units="{K: 1, K2: 1, V: 1}", people="{Al: pilot, Cy: pilot}"))
    assert sorted(f"{j.start:%H:%M}" for j in jobs) == ["09:00", "10:00"]


def test_a_test_by_hand_does_not_run_past_closing_but_a_soak_does(small):
    f = small(case("long", minutes=540) + case("next", minutes=120), go="2027-03-16 12:00")
    assert spans(plan(f)[0]) == {"long": "Mon 08:00-17:00", "next": "Tue 08:00-10:00"}
    f = small(case("long", minutes=540) + case("soak", minutes=120, more=", automated: true"), go="2027-03-16 12:00")
    assert spans(plan(f)[0])["soak"] == "Mon 17:00-19:00"


def test_what_ends_after_the_deadline_does_not_fit(small):
    jobs, left = plan(small(case("x", minutes=180) + case("y", minutes=75)))
    assert len(jobs) == 1 and len(left) == 1
    assert not plan(small(case("x", minutes=180) + case("y", minutes=60)))[1]


def test_a_borrowed_unit_counts_from_the_hour_it_arrives(small):
    more = "can_borrow: {K: {from: a friend, ready: 2027-03-15 10:00}}\nborrowed: [K]"
    jobs, left = plan(small(case("x", minutes=240) + case("y", minutes=120), people="{Al: pilot, Bo: bench}", more=more))
    assert spans(jobs) == {"x": "Mon 08:00-12:00", "y": "Mon 10:00-12:00"} and not left


def test_nothing_starts_before_the_candidate_is_built(small):
    jobs, _ = plan(small(case("x"), more="candidate_ready: 2027-03-15 10:00"))
    assert spans(jobs) == {"x": "Mon 10:00-11:00"}


def test_nobody_and_nothing_is_booked_twice_in_the_sample(files):
    rel = load(files)
    jobs, _ = plan(files)
    for key in (lambda j: j.who if j.who != "unattended" else None, lambda j: j.unit):
        for a in jobs:
            for b in jobs:
                if a is not b and key(a) and key(a) == key(b):
                    assert a.end <= b.start or b.end <= a.start
    for a in jobs:
        flying = [b for b in jobs if rel.cases[b.case].area == "flight" and b.start <= a.start < b.end]
        for v in ("Heron", "Kite"):
            assert sum(rel.configs[b.config]["vehicle"] == v for b in flying) <= rel.units[v]
