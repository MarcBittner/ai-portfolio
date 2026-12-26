import pytest

from offerdesk.desk import evaluate
from offerdesk.reader import read_rules
from offerdesk.sample import sample_state
from offerdesk.shapes import Carrier, Reading, Reply, State

GOOD = Carrier(name="Test Hauling", authority_days=900, cargo_cover=100_000)
NEW = Carrier(name="Eleven Days", authority_days=11, cargo_cover=100_000)


def state(*replies, **load) -> State:
    s = sample_state()
    return s.model_copy(update={"replies": list(replies), "load": s.load.model_copy(update=load)})


def reply(text, offer=2100, carrier=GOOD, **kw):
    ctx = {"offer": offer, "usual": 2100, "miles": 640, "pickup": 14 * 60}
    return Reply(carrier=carrier, offer=offer, text=text, reading=read_rules(text, **ctx), **kw)


def test_a_no_truck_reply_barely_moves_the_offer_while_a_price_refusal_does():
    start = evaluate(state()).advice.offer
    empty = evaluate(state(reply("loaded till Thursday"))).advice.offer
    low = evaluate(state(reply("too cheap"))).advice.offer
    assert start <= empty < low


def test_a_yes_from_a_new_authority_cannot_be_booked_and_teaches_nothing():
    before, after = evaluate(state()), evaluate(state(reply("yes send ratecon", 1500, NEW)))
    assert after.advice.kind == "offer" and after.rate == before.rate and after.ordinary == before.ordinary
    assert "authority" in after.replies[0].blocked and not after.replies[0].takeable


def test_a_good_yes_is_booked():
    d = evaluate(state(reply("yes that works")))
    assert d.advice.kind == "book" and d.advice.offer == 2100


def test_a_yes_that_arrives_after_pickup_is_not_booked():
    d = evaluate(state(reply("yes works, empty at 6pm")))
    assert d.advice.kind == "offer" and "after pickup" in d.replies[0].effect


def test_only_the_last_reply_can_still_be_taken():
    d = evaluate(state(reply("I need 2300"), reply("loaded")))
    assert [r.takeable for r in d.replies] == [False, False]
    assert evaluate(state(reply("I need 2300"))).replies[0].takeable


def test_a_fair_ask_is_taken_and_a_steep_one_is_not():
    assert evaluate(state(reply("I need 2075", 2050))).advice.kind == "take"
    assert evaluate(state(reply("I need 2900", 2050))).advice.kind == "offer"


def test_high_asks_stop_the_tool_from_sending_alone_and_a_person_must_approve():
    calm = evaluate(state())
    broken = evaluate(state(reply("2,750 today"), reply("need 2700", 2200)))
    assert calm.advice.approval == [] and any("ordinary" in a for a in broken.advice.approval)
    assert broken.advice.offer > calm.advice.offer + 200
    assert broken.advice.offer > broken.lane_only_offer


def test_an_offer_above_the_buy_limit_needs_approval():
    d = evaluate(state(customer_pays=2100))
    assert any("limit" in a for a in d.advice.approval)


def test_fewer_calls_left_means_a_higher_offer():
    assert evaluate(state(cover_by=9 * 60 + 30)).advice.offer > evaluate(state(cover_by=13 * 60)).advice.offer


def test_a_dearer_miss_means_a_higher_offer():
    a, b = (evaluate(state(cover_by=10 * 60, miss_cost=m)).advice.offer for m in (2600, 8000))
    assert a < b


def test_out_of_time():
    d = evaluate(state(cover_by=9 * 60))
    assert d.advice.kind == "missed" and d.calls_left == 0


def test_a_held_reply_counts_for_nothing_until_a_person_settles_it():
    r = reply("2100? no way")
    held = r.model_copy(update={"reading": r.reading.model_copy(update={"hold": "differ"})})
    d = evaluate(state(held))
    assert d.rate == evaluate(state()).rate and d.advice.kind == "settle"
    fixed = held.model_copy(update={"settled": Reading(kind="ask", amount=2600)})
    d = evaluate(state(fixed))
    assert d.advice.kind == "offer" and d.rate > evaluate(state()).rate


def test_an_unclear_reply_waits_for_a_person_too():
    assert evaluate(state(reply("what's the commodity?"))).advice.kind == "settle"


@pytest.mark.parametrize("amount", [100, 90000])
def test_an_amount_far_from_the_lane_is_held(amount):
    r = Reply(carrier=GOOD, offer=2100, text="x", reading=Reading(kind="ask", amount=amount))
    assert evaluate(state(r)).advice.kind == "settle"


def test_the_sample_path_ends_in_a_booking():
    from offerdesk.sample import next_reply
    s, kinds = sample_state(started=True), []
    for _ in range(4):
        d = evaluate(s)
        kinds.append((d.advice.kind, bool(d.advice.approval)))
        s = s.model_copy(update={"replies": [*s.replies, next_reply(s, d.advice.offer, use_model=False)]})
    end = evaluate(s)
    assert kinds == [("offer", False), ("offer", True), ("offer", True), ("offer", True)]
    assert end.advice.kind == "book" and any(r.blocked for r in end.replies)
    assert end.advice.offer == 2650 and (end.ladder.booked, end.ladder.calls) == (2690, 7)
