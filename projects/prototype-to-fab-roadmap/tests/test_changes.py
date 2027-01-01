import pytest
from plans import item, person, plan

from fabroadmap.changes import Refused, apply


def team():
    return plan(
        [person("Senior", "Port to C++", "Review", "Support", support=2), person("Second", "Port to C++", "Review", "Support"),
         person("DS 1", "Prototype", "Validate", craft="Data scientist"),
         person("DS 2", "Prototype", "Validate", craft="Data scientist")],
        [item("Model", ("Prototype", "DS 1", 4), ("Validate", "DS 2", 3), ("Port to C++", "Second", 5), ("Review", "Senior", 2),
              kind="Model"),
         item("Next", ("Port to C++", "Senior", 5), kind="Next generation", keep=True)])


def test_nobody_reviews_what_they_wrote():
    with pytest.raises(Refused, match="wrote"):
        apply(team(), {"type": "hand", "item": "Model", "step": "Review", "to": "Second"})
    with pytest.raises(Refused, match="wrote"):
        apply(team(), {"type": "hand", "item": "Model", "step": "Port to C++", "to": "Senior"})


def test_that_rule_still_holds_when_the_writing_is_done():
    p = team()
    p.items[0].steps[2].days = 0
    with pytest.raises(Refused, match="wrote"):
        apply(p, {"type": "hand", "item": "Model", "step": "Review", "to": "Second"})


def test_nobody_validates_their_own_prototype():
    with pytest.raises(Refused, match="built"):
        apply(team(), {"type": "hand", "item": "Model", "step": "Validate", "to": "DS 1"})


def test_a_step_goes_only_to_someone_who_can_do_it():
    with pytest.raises(Refused, match="cannot do"):
        apply(team(), {"type": "hand", "item": "Model", "step": "Port to C++", "to": "DS 1"})


def test_a_protected_item_is_not_paused():
    with pytest.raises(Refused, match="protected"):
        apply(team(), {"type": "pause", "item": "Next"})


def test_a_support_day_moves_and_the_total_stays():
    p = apply(team(), {"type": "support", "from": "Senior", "to": "Second"})
    assert [x.support for x in p.people] == [1, 1, 0, 0]
    with pytest.raises(Refused, match="does not know"):
        apply(team(), {"type": "support", "from": "Senior", "to": "DS 1"})


def test_a_failed_model_goes_back_and_is_validated_again():
    p = team()
    p.items[0].steps[0].days = p.items[0].steps[1].days = 0
    steps = apply(p, {"type": "fail", "item": "Model", "days": 8}).items[0].steps
    assert [(s.kind, s.days) for s in steps] == [("Prototype", 8), ("Validate", 3), ("Port to C++", 5), ("Review", 2)]


def test_only_a_model_can_fail_validation():
    with pytest.raises(Refused, match="no validation"):
        apply(team(), {"type": "fail", "item": "Next", "days": 8})


def test_a_change_does_not_touch_the_plan_it_was_given():
    p = team()
    before = p.model_dump()
    apply(p, {"type": "away", "person": "Senior", "days": 5})
    apply(p, {"type": "ai", "item": "Model", "on": True})
    assert p.model_dump() == before


@pytest.mark.parametrize("change", [{"type": "nonsense"}, {"type": "pause", "item": "No such"}, {"type": "pause"},
                                    {"type": "away", "person": "Senior", "days": 999},
                                    {"type": "cost", "item": "Model", "cost": -4}])
def test_a_bad_change_is_refused_in_words(change):
    with pytest.raises(Refused) as e:
        apply(team(), change)
    assert len(str(e.value)) > 10
