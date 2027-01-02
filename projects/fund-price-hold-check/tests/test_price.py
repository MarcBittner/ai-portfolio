from decimal import Decimal as D

from helpers import aside, money, run

from pricecheck import engine


def two_causes(amount="-2500.00"):
    held = "2026-12-31,holding,AAA,1000000,1.00,,,2026-12-31,p"
    return run([money(amount), held], [aside(amount[1:]), held])


def test_price_is_held_while_a_choice_could_move_it_a_cent():
    v = engine.judge(two_causes(), {})
    assert v.hold and "two possible causes" in v.sentence


def test_choosing_moves_price_and_releases():
    result = two_causes()
    first, second = engine.judge(result, {1: "1"}), engine.judge(result, {1: "2"})
    assert not first.hold and not second.hold
    assert first.price - second.price == D("0.025")


def test_neither_hands_it_to_the_accountant_and_holds():
    v = engine.judge(two_causes(), {1: "neither"})
    assert v.hold and "accountant" in v.sentence


def test_small_doubts_are_added_together():
    # Each could move the price by 0.6 cents: alone below one cent, together above it.
    one = run([money("600.00", "A")], [])
    assert not engine.judge(one, {}).hold
    assert engine.judge(run([money("600.00", "A"), money("600.00", "B")], []), {}).hold


def test_exactly_one_cent_holds_and_just_under_does_not():
    assert engine.judge(run([money("1000.00")], []), {}).hold
    assert not engine.judge(run([money("999.99")], []), {}).hold
