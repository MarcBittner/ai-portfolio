import pytest

from practice_desk import cpt


@pytest.mark.parametrize("minutes,code", [(16, "90832"), (37, "90832"), (38, "90834"), (52, "90834"), (53, "90837"), (120, "90837")])
def test_time_bands(minutes, code):
    d = cpt.decide(minutes)
    assert d.billable and [x["cpt"] for x in d.lines] == [code]


def test_under_floor_is_not_billable():
    d = cpt.decide(15)
    assert not d.billable and d.lines == []


@pytest.mark.parametrize("minutes,expected", [(30, [("90839", 1)]), (74, [("90839", 1)]), (75, [("90839", 1), ("90840", 1)]),
                                              (104, [("90839", 1), ("90840", 1)]), (105, [("90839", 1), ("90840", 2)])])
def test_crisis_bands_and_addon_units(minutes, expected):
    d = cpt.decide(minutes, crisis=True)
    assert [(x["cpt"], x["units"]) for x in d.lines] == expected


def test_crisis_below_30_is_not_billable():
    assert not cpt.decide(29, crisis=True).billable


def test_interactive_complexity_only_with_routine_psychotherapy():
    assert [x["cpt"] for x in cpt.decide(53, interactive=True).lines] == ["90837", "90785"]
    assert "90785" not in [x["cpt"] for x in cpt.decide(60, crisis=True, interactive=True).lines]


def test_charges_come_from_the_fee_schedule():
    d = cpt.decide(75, crisis=True)
    assert d.as_dict()["total_cents"] == cpt.FEES_CENTS["90839"] + cpt.FEES_CENTS["90840"]
