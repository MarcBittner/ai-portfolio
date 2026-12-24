"""Review hours and loans. Hours are whole half-hours inside the solver; the cases are small enough to do on paper."""
import pytest

from rollout.hours import Loan, LoanError, Need, cover, suggest
from rollout.intake import Reviewer


def rv(name, team, hours, *areas):
    return Reviewer(name=name, team=team, hours=hours, areas=areas)


def need(team, **areas):
    return {(team, a): h for a, h in areas.items()}


def test_the_only_expert_is_kept_for_the_area_only_they_know():
    people = [rv("P", "X", 4, "a", "b"), rv("Q", "X", 4, "a")]
    c = cover("X", need("X", a=4, b=4), people, [])
    assert c.covered == 8 and c.short == 0
    assert c.plan[("X", "b")] == {"P": 4}


def test_spare_hours_do_not_help_an_area_nobody_there_knows():
    c = cover("X", need("X", a=2, b=3), [rv("P", "X", 40, "a")], [])
    assert (c.covered, c.short) == (2, 3) and c.gaps == {"b": 3}


def test_a_loan_leaves_the_lender_and_reaches_the_borrower():
    people = [rv("P", "X", 6, "a", "b"), rv("Q", "Y", 1, "b")]
    loans = [Loan("P", "Y", "b", 4)]
    assert cover("Y", need("Y", b=5), people, loans).short == 0
    assert cover("X", need("X", a=5), people, loans).short == 3


@pytest.mark.parametrize("loan,words", [
    (Loan("P", "Y", "c", 1), "does not know"), (Loan("P", "Y", "b", 7), "only has"),
    (Loan("Z", "Y", "b", 1), "not in the reviewer list"), (Loan("P", "X", "a", 1), "own team"),
    (Loan("P", "Y", "b", 0.3), "half hours")])
def test_impossible_loans_are_refused(loan, words):
    people = [rv("P", "X", 6, "a", "b"), rv("Q", "Y", 1, "b")]
    with pytest.raises(LoanError, match=words):
        cover("Y", need("Y", b=5), people, [loan])


def test_two_loans_cannot_spend_the_same_hours():
    people = [rv("P", "X", 6, "a", "b")]
    with pytest.raises(LoanError, match="only has"):
        cover("Y", need("Y", b=5), people, [Loan("P", "Y", "b", 4), Loan("P", "Y", "a", 4)])


def test_the_generalist_is_saved_for_the_team_a_specialist_cannot_serve():
    people = [rv("G", "Z", 4, "a", "b"), rv("S", "Z", 4, "a")]
    needs = [Need("X", hold=need("X", a=4), widen=None), Need("Y", hold=need("Y", b=4), widen=None),
             Need("Z", hold={}, widen=None)]
    assert set(suggest(needs, people)) == {Loan("S", "X", "a", 4), Loan("G", "Y", "b", 4)}


def test_a_lender_is_never_left_short_to_let_another_team_widen():
    people = [rv("P", "X", 4, "a", "b"), rv("Q", "Y", 2, "b")]
    needs = [Need("X", hold=need("X", a=4), widen=None), Need("Y", hold=need("Y", b=2), widen=need("Y", b=4))]
    assert suggest(needs, people) == []


def test_when_only_some_teams_can_widen_the_most_teams_win():
    # 6 spare hours: X needs 6 more, Y and Z need 3 more each.
    people = [rv("P", "W", 6, "a")]
    needs = [Need("W", {}, None)] + [Need(t, {}, need(t, a=h)) for t, h in (("X", 6), ("Y", 3), ("Z", 3))]
    assert set(suggest(needs, people)) == {Loan("P", "Y", "a", 3), Loan("P", "Z", "a", 3)}


def test_one_lender_is_asked_where_one_is_enough():
    people = [rv("P", "Y", 1, "a"), rv("Q", "Z", 3, "a"), rv("R", "Z", 2, "a")]
    assert suggest([Need("X", need("X", a=3), None)], people) == [Loan("Q", "X", "a", 3)]
