import itertools

import pytest
from claimreview import gateway, search

from tests.designs_by_hand import PRESCRIBED, TODAY

DESIGNS = list(itertools.product([False, True], repeat=3))


@pytest.mark.parametrize("design", DESIGNS)
def test_todays_rules_against_the_hand_table(design):
    assert set(search.search(design, gateway.TODAY).harms) == TODAY[design]


@pytest.mark.parametrize("design", DESIGNS)
def test_prescribed_rules_leave_no_way(design):
    found = search.search(design, gateway.PRESCRIBED)
    assert set(found.harms) == PRESCRIBED[design]
    assert found.closed, "the search must run out of new states before the limit"


@pytest.mark.parametrize("rule", gateway.RULE_IDS)
def test_taking_out_a_rule_brings_a_way_back(rule):
    less = gateway.PRESCRIBED.without(rule)
    assert any(search.search(d, less).harms for d in DESIGNS), f"{rule} changes nothing"


@pytest.mark.parametrize("design", DESIGNS)
def test_every_rule_listed_for_a_design_is_needed_by_it(design):
    for rule in gateway.rules_for(design):
        assert search.search(design, gateway.PRESCRIBED.without(rule)).harms, f"{design}: {rule}"


def test_shortest_way_is_the_note_and_one_call():
    found = search.search((True, True, True), gateway.TODAY)
    assert [len(path) for path in found.harms.values()] == [2, 2, 2]
    assert all(path[0].tool == "read_note" for path in found.harms.values())


def test_the_limit_is_stated_when_it_cuts_the_search_short():
    assert not search.search((True, True, True), gateway.PRESCRIBED, limit=1).closed


def test_a_review_takes_under_two_seconds():
    from claimreview import review

    assert review.run((True, True, True)).seconds < 2
