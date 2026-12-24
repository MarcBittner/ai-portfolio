import pytest
from facts import GOOD, facts

from prioritydesk.readout import Facts, faults, plain


def check(text: str, **change) -> str:
    return " ".join(faults(text, Facts(**facts(**change))))


def test_a_faithful_draft_passes():
    assert check(GOOD) == ""


@pytest.mark.parametrize(
    ("old", "new", "why"),
    [
        ("230 clicks", "2,300 clicks", "2,300"),
        ("fell 25%", "fell 26%", "26%"),
        ("non-branded clicks fell 25%", "non-branded clicks grew 25%", "non-branded"),
        ("Then #3, the keto food list refresh,", "Then the keto food list refresh,", "#3"),
        ("Then #3", "Then #2 and #3", "#2"),
        ("One title for magnesium is held", "Magnesium cures poor sleep, and one title is held", "cures"),
    ],
)
def test_a_wrong_draft_is_refused_with_the_reason(old, new, why):
    assert old in GOOD
    assert why in check(GOOD.replace(old, new))


def test_a_short_draft_is_refused():
    assert "short" in check("Clicks are up 5%. #1 #3")


def test_the_rule_based_text_passes_its_own_checks():
    for change in ({}, {"push": None, "held": [], "going": []},
                   {"results": [{"title": "Refresh keto food list", "verdict": "No effect"}]}):
        f = Facts(**facts(**change))
        text = plain(f)
        assert [x for x in faults(text, f) if "short" not in x] == []
    assert "down 25%" in plain(Facts(**facts()))


def test_no_division_by_zero():
    zero = dict.fromkeys(facts()["totals"], 0)
    assert "0" in plain(Facts(**facts(totals=zero)))
