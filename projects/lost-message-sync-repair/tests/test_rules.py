from syncdesk.rules import merge

BASE = {"title": "a", "priority": "low", "status": "Todo", "due": "2027-01-10"}


def test_one_side_changed_is_written_to_the_other():
    result = merge(BASE, BASE | {"priority": "high"}, BASE)
    assert result.to_old == {"priority": "high"}
    assert result.to_tracker == {} and result.conflicts == {}


def test_different_fields_are_merged():
    result = merge(BASE, BASE | {"priority": "high"}, BASE | {"status": "Done"})
    assert result.to_old == {"priority": "high"}
    assert result.to_tracker == {"status": "Done"}
    assert result.conflicts == {}


def test_same_field_changed_differently_is_held_for_a_person():
    result = merge(BASE, BASE | {"priority": "high"}, BASE | {"priority": "urgent"})
    assert result.to_old == {} and result.to_tracker == {}
    assert result.conflicts == {"priority": ("high", "urgent")}


def test_same_new_value_on_both_sides_writes_nothing():
    both = BASE | {"priority": "high"}
    result = merge(BASE, both, both)
    assert result.to_old == {} and result.to_tracker == {} and result.conflicts == {}
    assert result.agreed["priority"] == "high"
