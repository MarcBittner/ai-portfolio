import pytest

from actp import parser
from actp.samples import SAMPLES


def test_parse_samples():
    rel = parser.parse_scope(SAMPLES[0]["text"])
    assert rel.name == "Billing retry and dunning release" and rel.budget_hours == 8
    assert [s.sid for s in rel.stories] == ["S1", "S2", "S3", "S4", "S5", "S6"]
    assert rel.stories[0].title == "Retry failed card payments"
    assert rel.stories[0].impact == "high" and rel.stories[0].risk == "high" and rel.stories[0].scope == "new"
    assert rel.stories[0].criteria[0].startswith("A failed card charge")
    assert rel.stories[-1].criteria == []


def test_aliases_and_defaults():
    rel = parser.parse_scope("Story: Thing\nImpact: h\nRisk: med\nScope: major\nCriteria:\n- Works as expected\n- none\n")
    s = rel.stories[0]
    assert (s.impact, s.risk, s.scope) == ("high", "medium", "new")
    assert s.criteria == ["Works as expected"]


def test_inline_criterion_and_budget():
    rel = parser.parse_scope("Release: R\nBudget hours: 5.5\n---\nStory: A\nCriteria: Inline criterion\n")
    assert rel.budget_hours == 5.5 and rel.stories[0].criteria == ["Inline criterion"]


@pytest.mark.parametrize("text,msg", [
    ("", "empty"),
    ("just some prose", "no stories"),
    ("Story: A\nImpact: huge\n", "unknown impact"),
    ("Story: A\nScope: rewrite\n", "unknown scope"),
    ("Budget hours: ten\n---\nStory: A\n", "not a number"),
    ("Budget hours: 0\n---\nStory: A\n", "between 0 and 80"),
])
def test_errors_are_explicit(text, msg):
    with pytest.raises(parser.ScopeError) as exc:
        parser.parse_scope(text)
    assert msg in str(exc.value)
