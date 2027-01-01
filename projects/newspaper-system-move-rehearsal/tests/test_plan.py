import pytest

from movedesk.estate import SYSTEMS
from movedesk.plan import check_moved, order


def step_of(steps, system):
    return next(i for i, s in enumerate(steps) if system in s["systems"])


def test_every_system_is_placed_once_and_after_what_it_calls():
    steps = order(set())
    assert sorted(x for s in steps for x in s["systems"]) == sorted(SYSTEMS)
    for name, system in SYSTEMS.items():
        for called in system.calls:
            assert step_of(steps, called) <= step_of(steps, name)


def test_two_writers_of_one_table_move_together():
    steps = order(set())
    assert step_of(steps, "signin") == step_of(steps, "subscriptions")
    assert "reader table" in steps[step_of(steps, "signin")]["reason"]


def test_moved_systems_leave_the_order():
    assert all("pictures" not in s["systems"] for s in order({"pictures"}))


@pytest.mark.parametrize("moved", [{"signin"}, {"nothing"}])
def test_a_state_that_cannot_happen_is_refused(moved):
    with pytest.raises(ValueError):
        check_moved(moved)
