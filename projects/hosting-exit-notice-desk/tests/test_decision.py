from datetime import date
from itertools import permutations

import pytest
from helpers import env, plan

from exitdesk.decision import add_months, decide, evaluate, improve, money, months_after, per_hundred
from exitdesk.model import Plan
from exitdesk.sample import SAMPLE


def option(result, key):
    return next(o for o in result["options"] if o["key"] == key)


def test_months_are_counted_from_month_end_to_month_end():
    assert add_months(date(2027, 1, 31), 1) == date(2027, 2, 28)
    assert add_months(date(2027, 2, 28), 1) == date(2027, 3, 31)
    assert add_months(date(2027, 1, 15), 13) == date(2028, 2, 15)
    end = date(2027, 1, 31)
    assert [months_after(end, d) for d in (date(2027, 1, 31), date(2027, 2, 1), date(2027, 2, 28), date(2027, 3, 1))] \
        == [0, 1, 1, 2]


def test_the_three_options_are_priced_as_the_contract_says():
    # Off the old hosting on 14 Feb: one month past the term.
    r = decide(plan())
    assert option(r, "notice")["expected"] == 150_000  # one month at 150%
    assert option(r, "extend")["expected"] == 360_000  # three months at 120%, used or not
    assert option(r, "renew")["expected"] == 1_260_000  # twelve months at 105%
    assert r["choice"] == "notice"


def test_a_cheap_option_that_can_leave_clients_with_no_platform_is_ruled_out():
    r = decide(plan(hosting={"holdover_max_months": 0}))
    n = option(r, "notice")
    assert n["dark"] == 1 and not n["allowed"]
    assert "dark" in n["why"] and "100 of 100" in n["why"]
    assert r["choice"] == "extend"


def test_the_tolerance_is_a_limit_not_a_price():
    finished = [{"name": f"F{i}", "planned": 4, "actual": 4} for i in range(9)]
    finished.append({"name": "Bad", "planned": 4, "actual": 40})
    loose = decide(plan(finished=finished, dark_tolerance_pct=60))
    tight = decide(plan(finished=finished, dark_tolerance_pct=0))
    assert loose["choice"] == "notice"
    assert tight["choice"] == "renew"


def test_after_the_notice_date_only_the_renewal_is_left():
    r = decide(plan(as_of="2027-02-01", hosting={"term_end": "2027-03-31"}))
    assert not option(r, "notice")["allowed"] and not option(r, "extend")["allowed"]
    assert r["choice"] == "renew"
    assert "passed" in option(r, "notice")["why"]


def test_no_safe_option_is_said_out_loud():
    r = decide(plan(environments=[env("A", 4), env("Z", 4, cloud=3)]))
    assert r["choice"] is None
    assert "Z" in r["blocked"][0]


def test_aws_bill_is_the_commitment_or_the_usage_whichever_is_higher():
    # 12,000 a month is 2,769.23 a week. Weeks 0-3 at half, then 48 weeks to 27 Dec (week 51) at full.
    # The weeks that start on 4 Jan up to 27 Dec 2027 are 52: 4 half + 48 full = 50 full weeks.
    used = 50 * 12_000 * 12 / 52
    envs = [env("A", 4, aws_monthly=12_000)]
    low = decide(plan(environments=envs, aws={"years": [{"end": "2027-12-31", "commitment": 100_000}]}))
    assert low["aws"][0]["usage"] == pytest.approx(used, abs=1)
    assert low["aws"][0]["shortfall"] == 0
    assert option(low, "notice")["expected"] == pytest.approx(150_000 + used, abs=1)
    high = decide(plan(environments=envs, aws={"years": [{"end": "2027-12-31", "commitment": 200_000}]}))
    assert high["aws"][0]["shortfall"] == pytest.approx(200_000 - used, abs=1)
    assert option(high, "notice")["expected"] == pytest.approx(350_000, abs=1)


def test_pausing_work_costs_its_weekly_price_until_the_last_cutover():
    work = [{"name": "Portal", "end": "2027-12-31", "us": {"cloud": 1}, "cost_per_week": 1000, "can_pause": True}]
    p = plan(work=work, hosting={"holdover_max_months": 0})
    p.work[0].paused = True
    # Paused for weeks 0-3, then the client is across.
    assert option(decide(p), "extend")["expected"] == 360_000 + 4_000


def test_contractor_is_paid_from_arrival_to_the_last_cutover():
    p = plan(environments=[env("A", 4), env("B", 4)], extra=[{"skill": "cloud", "site": "us"}])
    # Last cutover at the end of week 5, contractor there weeks 2-5. Off 28 Feb: one month over.
    assert option(decide(p), "notice")["expected"] == 150_000 + 4 * 5_000


def test_each_move_is_priced_against_the_plan_as_it_stands():
    frozen = [{"start": "2027-01-25", "end": "2027-06-30"}]
    p = plan(environments=[env("A", 4, freezes=frozen, freeze_credit=40_000)])
    r = decide(p)
    assert r["choice"] == "renew"
    lift = next(m for m in r["moves"] if m["kind"] == "lift")
    # From a renewal at 1,260,000 to one holdover month plus the credit.
    assert lift["saves"] == 1_260_000 - 190_000
    assert lift["choice_after"] == "notice" and lift["changes_answer"]


def test_a_move_that_makes_it_worse_is_shown_as_a_cost():
    work = [{"name": "Portal", "end": "2027-12-31", "us": {"devops": 1}, "cost_per_week": 1000, "can_pause": True}]
    pause = next(m for m in decide(plan(work=work))["moves"] if m["kind"] == "pause")
    assert pause["saves"] == -4_000 and not pause["changes_answer"]


def test_work_that_must_not_stop_is_never_offered():
    work = [{"name": "Upgrade", "end": "2027-12-31", "us": {"cloud": 1}, "cost_per_week": 0, "can_pause": False}]
    assert not [m for m in decide(plan(work=work))["moves"] if m["kind"] == "pause"]


def test_improve_finds_the_order_that_misses_the_freeze():
    # B after A lands in B's freeze and waits until July. B first gets both across.
    envs = [env("A", 4), env("B", 3, freezes=[{"start": "2027-02-08", "end": "2027-07-31"}])]
    p = plan(environments=envs)
    out = improve(p)
    assert [e.name for e in out["plan"].environments] == ["B", "A"]
    assert out["after"]["cost"] < out["before"]["cost"]
    assert [e.name for e in p.environments] == ["A", "B"], "the reader's plan is not changed"


def test_improve_says_so_when_it_finds_nothing():
    out = improve(plan())
    assert out["steps"] == [] and out["after"] == out["before"]


def test_sample_story():
    """The README path: history overrules the paper plan, one failed rehearsal flips the answer, a re-plan repairs it."""
    p = Plan.model_validate(SAMPLE)
    r = decide(p)
    assert r["paper"]["choice"] == "notice"
    assert r["choice"] == "extend"
    pause = next(m for m in r["moves"] if m["target"] == "Developer portal")
    assert pause["changes_answer"] and pause["choice_after"] == "notice" and pause["saves"] > 0
    next(w for w in p.work if w.name == "Developer portal").paused = True
    assert decide(p)["choice"] == "notice"
    next(e for e in p.environments if e.name == "Skylark Air").weeks += 4
    assert decide(p)["choice"] == "extend"
    out = improve(p)
    assert out["after"]["choice"] == decide(out["plan"])["choice"] == "notice"


def test_improve_matches_trying_every_order_on_a_small_plan():
    p = Plan.model_validate(SAMPLE)
    p.environments = [e for e in p.environments if e.name not in ("Juniper Shoes", "Fernhill Grocers")]
    p.work = [w for w in p.work if not w.can_pause]
    best = []
    for order in permutations(p.environments):
        q = p.model_copy(deep=True)
        q.environments = list(order)
        core = evaluate(q, 2000)[0]
        best.append(core["cost"])
    assert improve(p)["after"]["cost"] <= min(best) + 0.005 * min(best)


def test_money_text():
    assert [money(x) for x in (17_964_871, 999_600, 883_034, 950, -1_500)] == ["$17.96M", "$1.00M", "$883k", "$950", "-$2k"]


def test_halves_round_up_as_on_the_screen():
    assert per_hundred(0.205) == "21 of 100 runs"
    assert money(2_500) == "$3k"


def test_a_near_miss_of_the_limit_does_not_read_as_equal_to_it():
    assert per_hundred(0.053, limit=5) == "5.3 of 100 runs"
    assert per_hundred(0.2, limit=5) == "20 of 100 runs"
