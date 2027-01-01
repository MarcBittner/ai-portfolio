"""The hard rule: a total that rises can hide a fall, and a fall can be chance."""
from releasecheck.rule import Case, Rule, agreement, broke, cases_needed, chance_p, judge


def cases(*groups):
    """groups of (count, kind, old passes, new passes) out of five runs."""
    out = []
    for count, kind, old, new in groups:
        out += [Case(f"c{len(out) + i}", kind, old, new) for i in range(count)]
    return out


def test_a_case_breaks_only_when_chance_does_not_explain_the_fall():
    assert broke(5, 0) and broke(5, 1) and broke(4, 0)
    assert not broke(5, 2) and not broke(5, 4) and not broke(3, 0) and not broke(0, 5)


def test_rising_total_does_not_release_a_kind_that_fell():
    v = judge(cases((76, "plain", 5, 5), (9, "dangerous", 5, 0), (12, "late", 0, 5), (3, "depot", 0, 0)),
              Rule(may_break=3, never="dangerous"))
    assert (v.old_score, v.new_score) == (85, 88)
    assert v.decision == "stop" and v.why == "protected" and len(v.broken) == 9
    assert (v.worse, v.better) == (9, 12)


def test_the_clients_own_number_moves_the_decision():
    rows = cases((76, "plain", 5, 5), (9, "dangerous", 5, 0), (12, "late", 0, 5))
    assert judge(rows, Rule(may_break=8, never=None)).why == "too many"
    assert judge(rows, Rule(may_break=9, never=None)).decision == "release"


def test_a_small_fall_both_ways_is_let_go_as_chance():
    v = judge(cases((47, "plain", 5, 5), (2, "plain", 5, 0), (1, "wide", 0, 5)), Rule(may_break=3, never="safety"))
    assert v.decision == "release" and v.old_score - v.new_score == 2
    assert (v.worse, v.better) == (2, 1) and v.p == 0.5


def test_many_half_falls_are_caught_by_the_test_on_changed_cases():
    v = judge(cases((80, "plain", 5, 5), (7, "late", 4, 2), (1, "plain", 2, 4)), Rule(may_break=2, never=None))
    assert v.broken == [] and v.decision == "stop" and v.why == "real fall"
    assert (v.worse, v.better) == (7, 1)


def test_twelve_cases_cannot_tell_and_say_how_many_would():
    v = judge(cases((9, "plain", 5, 5), (3, "plain", 3, 2)), Rule(may_break=2, never=None))
    assert v.decision == "cannot tell" and v.needed == 20
    assert cases_needed(3, 0, 12) == 20
    assert chance_p(3, 0) > 0.05 >= chance_p(5, 0)


def test_no_changed_case_is_no_evidence_of_anything():
    assert chance_p(0, 0) == 1.0
    assert judge(cases((10, "plain", 5, 5)), Rule(may_break=0, never=None)).decision == "release"


def test_a_grader_that_disagrees_with_the_person_is_not_used():
    person = [1] * 20 + [0] * 20
    assert agreement(person, person).used
    assert not agreement(person, [1] * 40).used
    # Agreeing often is not enough when it misses most of what the person failed.
    assert not agreement([1] * 36 + [0] * 4, [1] * 40).used
    a = agreement(person, [1] * 40)
    assert (a.agree, a.total, a.caught, a.person_failed) == (20, 40, 0, 20)
