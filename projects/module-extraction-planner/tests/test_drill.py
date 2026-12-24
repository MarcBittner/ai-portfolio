"""Expected outcomes were worked out on paper for one local write and one write on the other side."""
import pytest

from extraction.drill import DESIGNS, drill, passes


def states(design, decision=False, remote=1):
    return {r.failure: r.state for r in drill(design, 1, remote, decision)}


def test_plain_call_leaves_half_when_the_reply_is_lost():
    assert states("call") == {
        "none": "whole", "caller_stops": "nothing", "other_down": "nothing",
        "reply_lost": "half", "stops_after_reply": "half",
    }


def test_retrying_the_call_turns_half_into_twice():
    assert states("retry") == {
        "none": "whole", "caller_stops": "whole", "other_down": "whole",
        "reply_lost": "twice", "stops_after_reply": "twice",
    }


def test_outbox_recovers_from_every_failure():
    s = states("outbox")
    assert s.pop("caller_stops") == "whole"
    assert set(s.values()) == {"whole"}


def test_a_decision_on_the_other_sides_row_needs_a_reservation():
    assert states("outbox", decision=True)["row_changes"] == "stale"
    assert states("retry", decision=True)["row_changes"] == "stale"
    reserve = states("reserve", decision=True)
    assert set(reserve.values()) <= {"whole", "nothing"}


def test_reservation_is_released_after_the_caller_dies():
    run = next(r for r in drill("reserve", 1, 1, True) if r.failure == "caller_stops")
    assert run.state == "nothing" and run.held is False


def test_a_decision_with_no_write_on_the_other_side():
    assert states("call", decision=True, remote=0)["reply_lost"] == "nothing"
    assert not passes("outbox", 1, 0, True)
    assert passes("reserve", 1, 0, True)


@pytest.mark.parametrize("local,remote", [(1, 1), (3, 2), (2, 5)])
def test_only_outbox_and_reserve_pass_when_both_sides_write(local, remote):
    assert [d for d in DESIGNS if passes(d, local, remote, False)] == ["outbox", "reserve"]
    assert [d for d in DESIGNS if passes(d, local, remote, True)] == ["reserve"]


def test_counts_show_which_write_happened_twice():
    lost = next(r for r in drill("retry", 2, 1, False) if r.failure == "reply_lost")
    assert (lost.local, lost.remote) == ((1, 1), (2,))


def test_retrying_is_enough_when_the_other_sides_write_can_be_repeated():
    assert {r.state for r in drill("retry", 1, 1, False, repeatable=True)} == {"whole"}
    assert not passes("call", 1, 1, False, repeatable=True)
    assert not passes("retry", 1, 1, True, repeatable=True)
