import pytest

from helpers import bet, log, people, review
from labsgate.engine import fit, plan

V = "validation"


def go(id, need, value=20, **over):
    return bet(id, needs={V: need}, value_per_case=value, **over)


def rows(*ids):
    return [log(i, 180, 20) for i in ids]


def decisions(p):
    return {b.id: b.decision for b in p.bets}


def test_fit_by_hand():
    # East has 12 and needs 16, so 4 come from West and cost 5 there. West has 12, needs 7: exactly enough.
    assert fit({"east": 12, "west": 12}, {"east": 0, "west": 0}, {"east": 16, "west": 7}, 0.25).short == 0
    f = fit({"east": 12, "west": 12}, {"east": 0, "west": 0}, {"east": 16, "west": 8}, 0.25)
    assert f.short == pytest.approx(0.8)  # 4 spare weeks in West are worth 3.2 in East
    # The same work, but its data may not leave East.
    assert fit({"east": 12, "west": 24}, {"east": 16, "west": 0}, {"east": 0, "west": 0}, 0.25).short == 4
    assert fit({"east": 12, "west": 12}, {"east": 0, "west": 0}, {"east": 13, "west": 13}, 0.25).short == 2


def test_the_most_valuable_set_goes_not_the_most_valuable_bet():
    # One specialist = 12 person-weeks. a alone fills them; b and c together are worth more.
    p = plan(review([go("a", 12, 30), go("b", 6, 20), go("c", 6, 20)], rows("a", "b", "c"), east=people(validation=1)))
    assert decisions(p) == {"a": "wait", "b": "transfer", "c": "transfer"}
    a = next(b for b in p.bets if b.id == "a")
    assert a.short == [{"skill": V, "hub": "east", "weeks": 12.0}]


def test_extending_a_doubtful_bet_pushes_out_a_proven_one():
    zombie = bet("z", hub="east", squad={V: 1}, needs={})
    bets = [go("a", 12), zombie]
    log_rows = [*rows("a"), log("z", 13, 3)]
    p = plan(review(bets, log_rows))
    assert decisions(p) == {"a": "transfer", "z": "stop"}
    p = plan(review(bets, log_rows, calls={"z": "continue"}))
    assert decisions(p) == {"a": "wait", "z": "continue"}
    assert p.bets[1].weeks == 4 and p.bets[1].overruled
    assert p.pushed_out == ["a"]
    assert p.net_change == pytest.approx(-p.bets[0].net)
    assert decisions(plan(review(bets, log_rows, calls={}))) == {"a": "transfer", "z": "stop"}


def test_proven_work_goes_before_a_continue():
    learner = bet("l", squad={V: 1}, needs={}, owner="")  # would be continue: no owner yet
    p = plan(review([go("a", 12), learner], [*rows("a", "l")]))
    assert decisions(p) == {"a": "transfer", "l": "pause"}
    p = plan(review([go("a", 11), learner], [*rows("a", "l")]))
    assert decisions(p) == {"a": "transfer", "l": "continue"}  # one week is all it needs


def test_a_bet_can_be_put_first_but_not_past_a_failed_check():
    bets = [go("a", 12, 30), go("b", 12, 20)]
    p = plan(review(bets, rows("a", "b"), east=people(validation=1), calls={"b": "go"}))
    assert decisions(p) == {"a": "wait", "b": "transfer"}
    p = plan(review([go("a", 12, owner="")], rows("a"), east=people(validation=1), calls={"a": "go"}))
    assert decisions(p) == {"a": "continue"} and p.bets[0].refused == "go"


def test_putting_two_first_that_do_not_fit_is_said_not_hidden():
    bets = [go("a", 12), go("b", 12)]
    p = plan(review(bets, rows("a", "b"), east=people(validation=1), calls={"a": "go", "b": "go"}))
    assert sorted(decisions(p).values()) == ["transfer", "wait"]
    assert [b.refused for b in p.bets if b.decision == "wait"] == ["go"]


def test_the_next_hire_is_the_one_that_starts_the_most_value():
    p = plan(review([go("a", 12, 30), go("b", 12, 20)], rows("a", "b"), east=people(validation=1)))
    h = p.next_hire
    assert (h["skill"], h["starts"]) == (V, ["b"]) and h["hub"] == "east"
    assert h["net"] == pytest.approx(next(b.net for b in p.bets if b.id == "b"))


def test_people_table_adds_up():
    p = plan(review([go("a", 14)], rows("a"), east=people(validation=1), west=people(validation=1)))
    east, west = (next(r for r in p.people if r["skill"] == V and r["hub"] == h) for h in ("east", "west"))
    assert east == {"skill": V, "hub": "east", "have": 12, "held": 0, "used": 12, "lent": 0, "left": 0}
    assert west["lent"] == 2.5 and west["left"] == 9.5  # 2 weeks of East's work cost 2.5 in West
