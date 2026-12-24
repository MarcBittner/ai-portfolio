"""Cases worked out by hand on a calendar. The plan starts Monday 5 January 2026; 40 h a week is 8 h a working day."""
import itertools
import random
from datetime import date, timedelta

import pytest
from helpers import MONDAY, system, workspace

from oneit.model import PlanError, add_months
from oneit.plan import make_plan


def jan(day):
    return date(2026, 1, day)


def test_forty_hours_end_on_friday_and_the_parallel_run_is_added():
    p = make_plan(workspace(system("fax", move_hours=40), system("chat", move_hours=8, wait_days=10,
                                                                   contract_end=jan(15))))
    assert p.order == ["chat", "fax"]
    assert p.items["chat"].work_done == jan(5) and p.items["chat"].off == jan(15)
    assert p.items["fax"].off == jan(12)  # 48 h: Friday takes 40, the last 8 fall on Monday
    assert p.money == 0


def test_people_in_use_add_work():
    p = make_plan(workspace(system("fax", move_hours=30, seats=20), minutes_per_person=30))
    assert p.items["fax"].hours == 40 and p.items["fax"].off == jan(9)


def test_the_bigger_renewal_is_saved_when_only_one_can_be():
    ws = workspace(system("fax", annual_cost=2_400, contract_end=jan(9)),
                   system("phones", annual_cost=12_000, contract_end=jan(9)))
    p = make_plan(ws)
    assert p.order == ["phones", "fax"]
    assert p.items["phones"].outcome == "ends" and p.items["fax"].outcome == "renews"
    assert p.money == 2_400 and p.items["fax"].paid_until == date(2027, 1, 9)


def test_a_short_term_renews_as_often_as_needed():
    # 360 h is nine weeks: Friday 6 March. Terms end 9 February and 9 March, so two renewals at 1,000 each.
    p = make_plan(workspace(system("fax", move_hours=360, contract_end=jan(9), term_months=1)))
    assert p.items["fax"].off == date(2026, 3, 6)
    assert p.items["fax"].money == 2_000


def test_what_signs_in_through_a_system_goes_first():
    ws = workspace(system("directory", contract_end=jan(9)), system("vpn", needs=["directory"]))
    p = make_plan(ws)
    assert p.order == ["vpn", "directory"]
    assert p.items["directory"].off == jan(16) and p.items["directory"].outcome == "renews"
    assert p.items["directory"].waits_for == ["vpn"]


def test_a_system_cannot_go_off_before_what_needs_it_is_off():
    ws = workspace(system("directory", move_hours=0), system("phones", move_hours=8, wait_days=28, needs=["directory"]))
    p = make_plan(ws)
    assert p.items["phones"].off == date(2026, 2, 2)
    assert p.items["directory"].off == date(2026, 2, 2)


def test_repointing_early_replaces_the_wait_with_hours():
    # 24 h directory + 8 h repoint = 32 h, done Thursday 8 January, one day before the contract ends.
    ws = workspace(system("directory", move_hours=24, contract_end=jan(9)),
                   system("vpn", needs=["directory"], repoint_hours=8, repoint_early=True))
    p = make_plan(ws)
    assert p.items["directory"].hours == 32 and p.items["directory"].off == jan(8)
    assert p.money == 0


def test_a_system_that_stays_is_always_repointed():
    ws = workspace(system("directory", move_hours=24), system("records", needs=["directory"], repoint_hours=16),
                   decisions={"records": "keep-all"})
    p = make_plan(ws)
    assert p.items["directory"].hours == 40
    assert "records" not in p.items


def test_a_passed_notice_date_means_the_contract_has_already_renewed():
    # Notice was due 90 days before 31 January, in November: a year is already bought.
    p = make_plan(workspace(system("fax", contract_end=jan(31), notice_days=90)))
    fax = p.items["fax"]
    assert fax.locked_money == 12_000 and fax.contract_end == date(2027, 1, 31) and fax.outcome == "ends"
    assert fax.notice_by == date(2026, 11, 2)
    assert p.money == 12_000


def test_notice_on_its_last_day_is_still_in_time():
    p = make_plan(workspace(system("fax", contract_end=jan(12), notice_days=7)))
    assert p.items["fax"].locked_money == 0 and p.items["fax"].notice_by == MONDAY


def test_notice_sent_and_late_leaves_clinics_without_the_system():
    ws = workspace(system("directory", contract_end=jan(9), notice="sent"), system("vpn", needs=["directory"]))
    p = make_plan(ws)
    d = p.items["directory"]
    assert d.outcome == "gap" and d.gap_days == 7 and p.clinic_days == 21
    assert p.money == 0


def test_clinics_come_before_money():
    # Phones save far more, but fax notice is sent and three clinics would have no fax for a week.
    ws = workspace(system("fax", contract_end=jan(9), notice="sent", annual_cost=100),
                   system("phones", contract_end=jan(9), annual_cost=900_000))
    p = make_plan(ws)
    assert p.order == ["fax", "phones"] and p.clinic_days == 0 and p.money == 900_000


def test_an_agreed_extension_is_paid_by_the_started_month():
    # Off 16 January, seven days past the end: one month at 1,000 plus 25%.
    ws = workspace(system("directory", contract_end=jan(9), notice="sent", bridge_months=2),
                   system("vpn", needs=["directory"]))
    p = make_plan(ws)
    assert p.items["directory"].outcome == "bridged" and p.money == 1_250 and p.clinic_days == 0


def test_an_extension_that_is_too_short_still_leaves_a_gap():
    ws = workspace(system("fax", move_hours=400, contract_end=jan(9), notice="sent", bridge_months=1))
    p = make_plan(ws)  # 400 h is ten weeks: Friday 13 March; the extension ends 9 February
    assert p.items["fax"].off == date(2026, 3, 13)
    assert p.items["fax"].gap_days == 32 and p.money == 1_250


def test_a_lost_week_moves_everything():
    assert make_plan(workspace(system("fax"), lost_weeks=[MONDAY])).items["fax"].off == jan(16)
    assert make_plan(workspace(system("fax"), lost_weeks=[jan(7)])).items["fax"].off == jan(16)


def test_contractor_hours_count_and_cost():
    ws = workspace(system("fax", move_hours=80), contractor_hours=40, contractor_weeks=1, contractor_rate=100)
    p = make_plan(ws)
    assert p.items["fax"].off == jan(9) and p.contractor_money == 4_000 and p.money == 4_000


def test_a_contractor_is_not_paid_for_a_lost_week():
    ws = workspace(system("fax", move_hours=80), contractor_hours=40, contractor_weeks=1, lost_weeks=[MONDAY])
    assert make_plan(ws).items["fax"].off == jan(16)


def test_equal_money_puts_the_system_without_second_factor_first():
    p = make_plan(workspace(system("fax"), system("old", mfa=False)))
    assert p.order == ["old", "fax"]


def test_protect_forces_the_order_and_says_when_it_cannot():
    ws = workspace(system("fax", annual_cost=2_400, contract_end=jan(9)),
                   system("phones", annual_cost=12_000, contract_end=jan(9)), protect=["fax"])
    p = make_plan(ws)
    assert p.order == ["fax", "phones"] and p.money == 12_000 and p.unprotected == []
    late = make_plan(workspace(system("fax", move_hours=80, contract_end=jan(9)), protect=["fax"]))
    assert late.unprotected == ["fax"] and late.items["fax"].outcome == "renews"


def test_circular_needs_are_named():
    ws = workspace(system("vpn", needs=["phones"]), system("phones", needs=["vpn"]))
    with pytest.raises(PlanError, match="Vpn.*Phones|Phones.*Vpn"):
        make_plan(ws)


def test_no_hours_is_explained():
    with pytest.raises(PlanError, match="team hours"):
        make_plan(workspace(system("fax"), team_hours=0))


def test_moved_and_off_systems_need_no_work():
    p = make_plan(workspace(system("fax", status="moved", wait_days=20), system("chat", status="off")))
    assert p.items["fax"].hours == 0 and p.items["fax"].off == MONDAY
    assert p.items["chat"].off == MONDAY and p.order == ["fax"]


def test_month_ends():
    assert add_months(date(2026, 1, 31), 1) == date(2026, 2, 28)
    assert add_months(date(2027, 11, 30), 3) == date(2028, 2, 29)
    assert add_months(date(2026, 12, 15), 12) == date(2027, 12, 15)


def test_the_order_found_is_as_good_as_trying_every_order():
    rng = random.Random(7)
    for _ in range(40):
        jobs = []
        for i in range(5):
            jobs.append(system(
                f"s{i}", function=f"f{i}", annual_cost=rng.randrange(1_000, 90_000), move_hours=rng.randrange(0, 90),
                wait_days=rng.choice([0, 7, 28]), contract_end=MONDAY + timedelta(rng.randrange(5, 70)),
                notice=rng.choice(["none", "none", "sent"]), clinics=rng.randrange(1, 6),
                term_months=rng.choice([1, 12]), bridge_months=rng.choice([0, 0, 2]),
                needs=[f"s{rng.randrange(i)}"] if i and rng.random() < .5 else []))
        p = make_plan(workspace(*jobs))
        best = min(brute(jobs, order) for order in itertools.permutations(range(5)) if allowed(jobs, order))
        assert (p.clinic_days, p.money) == best and p.proven


def allowed(jobs, order):
    place = {jobs[i]["id"]: n for n, i in enumerate(order)}
    return all(place[j["id"]] < place[n] for j in jobs for n in j["needs"])


def brute(jobs, order):
    """A second, slower reading of the same rules, written without the planner."""
    used, off, gap, money = 0, {}, 0, 0
    for i in order:
        j = jobs[i]
        used += j["move_hours"]
        day, left = MONDAY, used
        while True:
            if day.weekday() < 5:
                left -= 8
            if left <= 0:
                break
            day += timedelta(1)
        off[j["id"]] = max([day + timedelta(j["wait_days"])] + [off[k["id"]] for k in jobs if j["id"] in k["needs"]])
        end, late = j["contract_end"], off[j["id"]]
        if late <= end:
            continue
        months = next(m for m in range(1, 200) if add_months(end, m) >= late)
        bridge = round(min(months, j["bridge_months"]) * j["annual_cost"] / 12 * 1.25)
        if j["notice"] == "sent":
            money += bridge
            gap += max(0, (late - add_months(end, j["bridge_months"])).days) * j["clinics"]
        else:
            terms = -(-months // j["term_months"])
            renew = round(j["annual_cost"] * j["term_months"] / 12) * terms
            money += min(renew, bridge) if months <= j["bridge_months"] else renew
    return gap, money


def test_notice_needs_days_to_spare_until_it_is_sent():
    # Off Friday 9 January, contract ends Wednesday 14 January: five days to spare.
    fax = {"contract_end": jan(14)}
    assert make_plan(workspace(system("fax", **fax), spare_days=5)).items["fax"].outcome == "ends"
    assert make_plan(workspace(system("fax", **fax), spare_days=6)).items["fax"].outcome == "renews"
    assert make_plan(workspace(system("fax", **fax, notice="sent"), spare_days=6)).items["fax"].outcome == "ends"


def test_a_sent_notice_gets_its_reserve_before_other_work():
    ws = workspace(system("old", mfa=False), system("phones", contract_end=jan(17), notice="sent"), spare_days=7)
    assert make_plan(ws).order == ["phones", "old"]


def test_a_pin_never_leaves_a_clinic_without_a_system():
    ws = workspace(system("fax", contract_end=jan(9), notice="sent"), system("phones", contract_end=jan(9)),
                   protect=["phones"])
    p = make_plan(ws)
    assert p.order == ["fax", "phones"] and p.clinic_days == 0 and p.unprotected == ["phones"]
