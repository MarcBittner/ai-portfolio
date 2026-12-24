import pytest

from helpers import bet, log, review
from labsgate.engine import interval, plan, required

PASS = log("a", 180, 20)  # 90% of 200, bar 75


def one(b, rows, **rules):
    return plan(review([b], [rows], **rules)).bets[0]


def test_interval_by_hand():
    # 8 of 10 at z = 1.645: centre 0.7361, half width 0.1953
    lo, hi = interval(8, 10)
    assert lo == pytest.approx(0.5408, abs=1e-3) and hi == pytest.approx(0.9314, abs=1e-3)
    assert interval(0, 0) == (0, 1)


def test_required_by_hand():
    # 8 of 10 so far, bar 60%, 10 more: 16 of 20 has a low end of 0.627, 15 of 20 has 0.571. So 8 more are needed.
    assert required(8, 10, 10, 0.60) == 8
    assert required(8, 10, 2, 0.90) is None


def test_a_proven_bet_with_everything_in_place_goes():
    assert one(bet(), PASS).decision == "transfer"
    assert one(bet(stage="product", invited=10), PASS).decision == "scale"


def test_the_squads_own_cases_do_not_count():
    rows = log("a", 64, 36) + log("a", 100, 0, people=2, prefix="s")
    b = one(bet(squad_logins=["s0", "s1"]), rows)
    assert (b.kept, b.cases, b.squad_cases) == (64, 100, 100)
    assert b.decision == "stop" and b.reason == "missed"
    assert one(bet(), rows).decision == "transfer"  # the same log, with nobody marked as squad


def test_continue_only_when_the_extension_can_settle_it():
    # 40 of 50 = 80%, bar 75: open. 6 or 7 cases a week.
    open_bet = one(bet(), log("a", 40, 10), extension_weeks=12)
    assert open_bet.decision == "continue" and "evidence" in open_bet.open_points
    # Same rate, 2 cases a week: 8 more cases cannot lift the low end over the bar.
    slow = one(bet(), log("a", 13, 3), extension_weeks=4)
    assert slow.decision == "stop" and slow.reason == "cannot_settle"
    assert slow.extension_cases == 8


def test_a_used_extension_is_not_given_twice():
    assert one(bet(extension_used=True), log("a", 40, 10), extension_weeks=12).reason == "extension_used"


def test_one_person_is_not_a_workflow():
    rows = log("a", 90, 10, people=1) + log("a", 63, 7, people=6, prefix="v")
    b = one(bet(), rows)
    assert b.top_share == pytest.approx(100 / 170)
    assert b.decision == "continue" and b.open_points == ["people"]


def test_nobody_outside_the_squad():
    b = one(bet(squad_logins=[f"u{i}" for i in range(6)]), PASS)
    assert b.decision == "stop" and b.reason == "nobody"


def test_spend_outside_the_gateway_blocks_the_move():
    # 200 cases at $1 in the log, $400 on the invoice: half the spend is not seen.
    b = one(bet(invoice=400), PASS)
    assert b.gateway_share == pytest.approx(0.5)
    assert b.decision == "continue" and b.open_points == ["gateway"] and b.weeks == 2
    assert b.cost_per_case == pytest.approx(2.0)  # the invoice pays for every case, seen or not


def test_missing_standards_and_owner():
    b = one(bet(missing=["Rollback", "Tracing"], owner=""), PASS)
    assert b.open_points == ["owner", "standards"] and b.weeks == 2
    assert one(bet(missing=["Rollback", "Tracing"], invoice=400), PASS).weeks == 4  # same engineers, one after the other


def test_a_proven_bet_gets_time_to_fix_even_after_its_extension():
    assert one(bet(owner="", extension_used=True), PASS).decision == "continue"


def test_a_popular_bet_that_loses_money_stops():
    # Low end of 180/200 is about 0.86. 0.86 x $5 = $4.3 a case, against $6 to run.
    b = one(bet(value_per_case=5), log("a", 180, 20, cost=6))
    assert b.decision == "stop" and b.reason == "loses_money" and b.net < 0


def test_net_value_by_hand():
    lo, _ = interval(180, 200)
    assert one(bet(), PASS).net == pytest.approx(10_000 * (lo * 20 - 1))
