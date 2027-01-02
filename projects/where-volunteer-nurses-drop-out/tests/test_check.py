import pytest
from conftest import DATA, SETS

from nursedrop import check, count, load


@pytest.mark.parametrize("name", SETS)
def test_no_two_people_are_joined_and_every_fault_is_a_split(name):
    """The only faults the rules may leave are nurses they had too little to join."""
    result = count.count(load.season(DATA / name))
    score = check.ours(result, DATA / name)
    assert score["joined"] == 0
    assert score["wrong"] == score["twice"]
    assert check.reports(result, DATA / name)["wrong"] > score["wrong"]


@pytest.mark.parametrize("name", SETS)
def test_everybody_has_an_answer(name):
    rows, person_of, truth = check.answers(DATA / name)
    assert set(person_of.values()) == set(truth)
