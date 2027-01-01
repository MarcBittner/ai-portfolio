"""Taking a change back without undoing anybody else's."""
import pytest

from teamonboard.changes import Blocked, State, change_by_hand, switch_on, take_back
from teamonboard.plan import make_plan
from teamonboard.rights import all_rights
from teamonboard.world import load_requests, load_world

REQUESTS = load_requests()
# Somebody else's changes, made between the onboardings.
OTHERS = [
    [("set", "finance", "calendar", True)],
    [("set", "operations", "data_analysis", False)],
    [("set", "nursing", "image_gen", True)],
    [("set", "research", "file_upload", True)],
    [("set", "imaging_dept", "scheduled_task", True)],
    [("set", "pharmacy", "calendar", True)],
]


def run(skip=None, given="own_without"):
    """All requests in turn with other changes in between, optionally without one of them."""
    state, numbers = State(load_world()), {}
    for i, (request, other) in enumerate(zip(REQUESTS, OTHERS)):
        if i != skip:
            plan = make_plan(state.world, request, given)
            if plan.ops:
                numbers[i] = switch_on(state, plan).number
        change_by_hand(state, other)
    return state, numbers


@pytest.mark.parametrize("given", ["own", "own_without"])
def test_taking_one_back_leaves_every_person_as_if_it_never_happened(given):
    _, every = run(given=given)
    assert len(every) >= 3
    for i, number in every.items():
        state, _ = run(given=given)
        take_back(state, number)
        assert all_rights(state.world) == all_rights(run(skip=i, given=given)[0].world), REQUESTS[i].id


def test_a_later_change_that_rests_on_it_stops_the_undo_and_is_named():
    state = State(load_world())
    first = switch_on(state, make_plan(state.world, REQUESTS[0], "own_without"))
    role = next(op.role for op in first.ops if op.kind == "role")
    later = change_by_hand(state, [("set", role, "image_gen", True)])
    before = all_rights(state.world)
    with pytest.raises(Blocked) as stopped:
        take_back(state, first.number)
    assert stopped.value.by.number == later.number and f"change {later.number}" in str(stopped.value)
    assert all_rights(state.world) == before
    take_back(state, later.number)
    take_back(state, first.number)
    assert all_rights(state.world) == all_rights(load_world())


def test_a_value_somebody_else_has_since_changed_is_left_as_they_set_it():
    state = State(load_world())
    mine = change_by_hand(state, [("set", "finance", "image_gen", True)])
    state.world.roles["finance"].perms["image_gen"] = False  # outside the record
    take_back(state, mine.number)
    assert state.world.roles["finance"].perms["image_gen"] is False


def test_the_record_says_who_asked_who_approved_when_and_which_rules():
    state = State(load_world())
    entry = switch_on(state, make_plan(state.world, REQUESTS[0], "own_without"))
    assert "Surgery scheduling" in entry.asked_by and entry.approved_by and entry.at and entry.rules
    assert all(" → " in line for line in entry.changes)
    with pytest.raises(ValueError):
        take_back(state, 99)
