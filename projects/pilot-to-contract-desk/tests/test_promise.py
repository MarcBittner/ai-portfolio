"""What a pilot proves, worked out by hand."""
import itertools

import pytest

from pilotdesk.promise import Choice, Terms, cases_to_prove, counted, half_of, judge, options, pilot_average, search
from pilotdesk.tables import Case, Kind

TERMS = Terms(bar=0.9, person_hour=60, credit=1000)
FORM, SCAN = Kind("Form", 100, 10, 50), Kind("Scan", 100, 10, 50)


def runs(kind, design, right, wrong, confidence=0.9, cost=0.1, start=0):
    return [Case(f"{kind}-{start + i}", kind, design, confidence, i < right, cost) for i in range(right + wrong)]


def test_cases_are_dealt_to_the_two_halves_in_turn_within_each_kind():
    cases = runs("Form", "A", 3, 0) + runs("Scan", "A", 3, 0) + runs("Form", "B", 3, 0)
    halves = half_of(cases)
    assert [halves["Form", f"Form-{i}"] for i in range(3)] == [0, 1, 0]
    assert [halves["Scan", f"Scan-{i}"] for i in range(3)] == [0, 1, 0]    # the same for each design, so designs stay comparable


def test_counts_split_by_threshold():
    cases = runs("Form", "A", 4, 1, confidence=0.8) + runs("Form", "A", 1, 2, confidence=0.5, start=10)
    assert counted(cases, Choice("A", 0.7)) == (4, 1, 3)
    assert counted(cases, Choice("A", 0)) == (5, 3, 0)
    assert counted(cases, Choice(None, 0)) == (0, 0, 8)


def test_the_pilot_average_hides_a_different_mix():
    # 9 easy cases all right, 1 hard one wrong: 90%. The client has as many hard as easy ones.
    cases = runs("Form", "A", 9, 0) + runs("Scan", "A", 0, 1)
    assert pilot_average(cases, "A") == pytest.approx(0.9)
    j = judge(cases, [FORM, SCAN], {"Form": Choice("A", 0), "Scan": Choice("A", 0)}, TERMS)
    # With one right and one wrong added to each: 10/11 and 1/3, in equal parts.
    assert j.right == pytest.approx((10 / 11 + 1 / 3) / 2, abs=0.01)


def test_the_floor_is_the_tenth_percentile():
    # One kind, 20 right of 20: Beta(21, 1), whose 10% point is 0.1 ** (1 / 21) = 0.896.
    j = judge(runs("Form", "A", 20, 0), [FORM], {"Form": Choice("A", 0)}, TERMS)
    assert j.right_floor == pytest.approx(0.1 ** (1 / 21), abs=0.004)
    assert j.miss == pytest.approx(0.9 ** 21, abs=0.015)     # the chance that the true rate is under 90%
    assert j.alone == 1 and j.alone_floor == 1


def test_what_goes_to_a_person_is_not_a_mistake_and_not_a_saving():
    cases = runs("Form", "A", 98, 0) + runs("Scan", "A", 0, 98)
    j = judge(cases, [FORM, SCAN], {"Form": Choice("A", 0), "Scan": Choice(None, 0)}, TERMS)
    assert j.alone == pytest.approx(0.5)
    assert j.right == pytest.approx(0.99, abs=0.002)
    # 100 forms a month: 10 minutes at 60 an hour is 1000 saved, runs cost 10, one in a hundred is wrong at 50 each.
    assert j.saving == pytest.approx(1000 - 10 - 50, abs=10)


def test_a_case_that_is_handed_over_has_still_cost_a_run():
    cases = runs("Form", "A", 50, 0, confidence=0.9) + runs("Form", "A", 0, 50, confidence=0.1, start=50)
    j = judge(cases, [FORM], {"Form": Choice("A", 0.5)}, TERMS)
    assert j.alone == pytest.approx(0.5, abs=0.01)
    assert j.saving == pytest.approx(500 - 10 - 100 * 0.5 * (1 / 52) * 50, abs=12)


def test_nothing_automated_promises_nothing():
    j = judge(runs("Form", "A", 5, 0), [FORM], {"Form": Choice(None, 0)}, TERMS)
    assert j.right is None and j.right_floor is None and j.alone == 0 and j.saving == 0 and j.miss == 0


def test_how_many_cases_without_a_mistake_prove_the_bar():
    # 0.1 ** (1 / (n + 1)) >= 0.9 needs n + 1 >= 21.85
    assert cases_to_prove(0.9) == 21
    assert cases_to_prove(0.5) == 3


def brute(cases, kinds, terms, forced):
    best = None
    sets = [options(cases, k, k.name in forced) for k in kinds]
    for pick in itertools.product(*sets):
        w = [k.monthly for k in kinds]
        auto = sum(x * o.alone for x, o in zip(w, pick, strict=True))
        if auto:
            right = sum(x * o.alone * o.right for x, o in zip(w, pick, strict=True)) / auto
            sd = sum((x * o.alone / auto) ** 2 * o.var for x, o in zip(w, pick, strict=True)) ** 0.5
            if right - 1.2816 * sd < terms.bar:
                continue
        value = sum(o.value(k, terms) for k, o in zip(kinds, pick, strict=True))
        if best is None or value > best + 1e-9:
            best = value
    return best


def test_the_search_finds_what_trying_everything_finds():
    import random
    rnd = random.Random(5)
    for _ in range(8):
        kinds = [Kind(n, rnd.randint(50, 400), rnd.randint(4, 20), rnd.choice([20, 60, 200])) for n in ("Form", "Scan", "Mail")]
        cases = []
        for k in kinds:
            for i in range(60):
                for d, p in (("A", 0.97), ("B", 0.85)):
                    c = round(rnd.random(), 2)
                    cases.append(Case(f"{k.name}-{i}", k.name, d, c, rnd.random() < p * (0.7 + 0.3 * c), 0.1))
        got = search(cases, kinds, TERMS, set())
        want = brute(cases, kinds, TERMS, set())
        have = {o.choice: o for k in kinds for o in options(cases, k, False) if o.choice == got[k.name]}
        assert have
        value = sum(next(o for o in options(cases, k, False) if o.choice == got[k.name]).value(k, TERMS) for k in kinds)
        assert value == pytest.approx(want, abs=1e-6)


def test_a_kind_the_client_wants_automated_never_goes_to_a_person_and_may_have_no_answer():
    cases = runs("Form", "A", 60, 0) + runs("Scan", "A", 5, 25)
    free = search(cases, [FORM, SCAN], TERMS, set())
    assert free["Scan"].design is None and free["Form"].design == "A"
    assert search(cases, [FORM, SCAN], TERMS, {"Scan"}) is None


def test_both_signed_numbers_hold_together_in_about_8_of_10_worlds():
    import numpy as np

    # The sample plan on the checking half: right, wrong and handed over, at the client's volumes.
    rng, n = np.random.default_rng(3), 200_000
    alone, right = np.zeros(n), np.zeros(n)
    for monthly, good, bad, person in ((3000, 74, 0, 1), (4200, 34, 1, 7), (2200, 19, 0, 6)):
        a = monthly * rng.beta(good + bad + 1, person + 1, n)
        alone += a
        right += a * rng.beta(good + 1, bad + 1, n)
    rate = right / alone
    both = (rate >= np.quantile(rate, 0.1)) & (alone >= np.quantile(alone, 0.1))
    assert both.mean() == pytest.approx(0.81, abs=0.01)
