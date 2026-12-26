from datetime import date

import pytest

from negotiator.policy import Handoff, Offer, Reading, next_offer, one_off

ACCOUNT = {"seats": 40, "active_seats": 26, "unit_cents": 48000, "floor_cents": 39000, "renews_on": date(2027, 3, 1)}
TODAY = date(2027, 1, 4)


def offer(rung, bp=0, seats=40):
    return Offer(rung=rung, discount_bp=bp, years=2 if rung == 3 else 1, prepay=rung >= 2, seats=seats,
                 unit_cents=48000, total_cents=48000 * seats, valid_until=TODAY)


def ask(bp=None, seats=None, price=True, person=None):
    return Reading(discount_bp=bp, seats=seats, price_objection=price, person=person)


def test_an_ask_beyond_the_rules_moves_one_step_only():
    first = next_offer(ACCOUNT, ask(3000), offer(0), TODAY)
    assert (first.rung, first.discount_bp) == (1, 0)
    second = next_offer(ACCOUNT, ask(3000), first, TODAY)
    assert (second.rung, second.discount_bp, second.years, second.prepay) == (2, 800, 1, True)
    third = next_offer(ACCOUNT, ask(3000), second, TODAY)
    assert (third.rung, third.discount_bp, third.years) == (3, 1500, 2)


def test_after_the_last_step_a_person_decides():
    with pytest.raises(Handoff, match="last step"):
        next_offer(ACCOUNT, ask(3000), offer(3, 1500), TODAY)


def test_never_gives_more_than_was_asked():
    o = next_offer(ACCOUNT, ask(1000), offer(0), TODAY)
    assert (o.rung, o.discount_bp, o.years, o.unit_cents) == (3, 1000, 2, 43200)


def test_a_written_offer_is_never_made_worse():
    o = next_offer(ACCOUNT, ask(500), offer(2, 800, seats=26), TODAY)
    assert (o.rung, o.discount_bp, o.seats) == (2, 800, 26)


def test_seats_stop_at_the_number_in_use():
    o = next_offer(ACCOUNT, ask(3000, seats=20), offer(1), TODAY)
    assert o.seats == 26
    assert (o.unit_cents, o.total_cents) == (44160, 1148160)


def test_a_seat_question_alone_does_not_move_the_price():
    o = next_offer(ACCOUNT, ask(seats=30, price=False), offer(0), TODAY)
    assert (o.rung, o.seats, o.unit_cents) == (0, 30, 50400)


def test_a_price_under_the_floor_goes_to_a_person():
    cheap = ACCOUNT | {"unit_cents": 40000}
    with pytest.raises(Handoff, match="floor"):
        next_offer(cheap, ask(800), offer(1), TODAY)


def test_reserved_topics_and_unread_replies_go_to_a_person():
    with pytest.raises(Handoff, match="contract terms"):
        next_offer(ACCOUNT, ask(500, person="contract terms"), offer(0), TODAY)
    with pytest.raises(Handoff, match="neither"):
        next_offer(ACCOUNT, ask(price=False), offer(0), TODAY)


def test_the_floor_holds_for_a_person_too():
    assert one_off(ACCOUNT, 1800, 1, offer(3, 1500, seats=26), TODAY).unit_cents == 39360
    with pytest.raises(ValueError, match="floor"):
        one_off(ACCOUNT, 2000, 1, offer(3, 1500), TODAY)
    with pytest.raises(ValueError, match="already offered"):
        one_off(ACCOUNT, 1000, 2, offer(3, 1500), TODAY)


def test_an_offer_ends_before_the_contract_does():
    assert next_offer(ACCOUNT, ask(800), offer(1), TODAY).valid_until == date(2027, 1, 18)
    assert next_offer(ACCOUNT | {"renews_on": date(2027, 1, 10)}, ask(800), offer(1), TODAY).valid_until \
        == date(2027, 1, 9)


@pytest.mark.parametrize("reading", [ask(), ask(2500), ask(seats=30, price=False)])
def test_after_a_one_off_price_a_person_decides_again(reading):
    given = one_off(ACCOUNT, 1600, 1, offer(3, 1500), TODAY)
    with pytest.raises(Handoff, match="person") as stop:
        next_offer(ACCOUNT, reading, given, TODAY)
    assert stop.value.price


def test_more_than_twice_the_seats_goes_to_a_person():
    assert next_offer(ACCOUNT, ask(seats=80, price=False), offer(0), TODAY).seats == 80
    with pytest.raises(Handoff, match="81 seats"):
        next_offer(ACCOUNT, ask(seats=81, price=False), offer(0), TODAY)
