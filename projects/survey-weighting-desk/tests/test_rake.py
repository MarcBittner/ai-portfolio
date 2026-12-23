import pytest

from surveyweight import survey
from surveyweight.rake import margin_of_error, rake

TARGETS = {v: {level: pop for level, (pop, _) in s["levels"].items()} for v, s in survey.VARIABLES.items()}


def test_raking_hits_every_target_and_keeps_mean_weight_one():
    raked = rake(survey.sample(), TARGETS, cap=10)
    assert raked.max_gap <= 0.0005
    assert sum(raked.weights) / len(raked.weights) == pytest.approx(1)
    assert raked.design_effect > 1
    assert raked.effective_n < 1200


def test_a_tight_cap_leaves_a_gap_but_less_variance():
    loose = rake(survey.sample(), TARGETS, cap=10)
    tight = rake(survey.sample(), TARGETS, cap=1.3)
    assert tight.max_gap > loose.max_gap
    assert tight.design_effect < loose.design_effect


@pytest.mark.parametrize("cap", [1, 1.3, 5])
def test_every_weight_stays_inside_the_cap(cap):
    weights = rake(survey.sample(), TARGETS, cap=cap).weights
    assert min(weights) >= 1 / cap - 1e-9
    assert max(weights) <= cap + 1e-9


def test_no_variables_means_no_weighting():
    raked = rake(survey.sample(), {}, cap=5)
    assert set(raked.weights) == {1.0}
    assert raked.design_effect == pytest.approx(1)


def test_bad_input_is_rejected():
    with pytest.raises(ValueError):
        rake([], TARGETS, cap=5)
    with pytest.raises(ValueError):
        rake(survey.sample(10), TARGETS, cap=0.5)


def test_margin_shrinks_with_more_responses():
    assert margin_of_error(0.5, 1000) < margin_of_error(0.5, 100)
