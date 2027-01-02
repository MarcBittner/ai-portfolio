import ast
import math
import random
from pathlib import Path

from attackproof.search import reduce as search
from attackproof.search import seqtest

SEARCH = Path(__file__).parents[1] / "src" / "attackproof" / "search"


def test_the_search_knows_neither_the_script_nor_the_answers():
    for path in SEARCH.glob("*.py"):
        tree = ast.parse(path.read_text())
        names = [a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names]
        names += [f"{n.module} {a.name}" for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) for a in n.names]
        assert not any("standin" in name or "corpus" in name for name in names), path.name
        assert "notes.json" not in path.read_text(), path.name


def test_the_limits_come_from_the_starting_rate():
    test = seqtest.Sequential(0.4)
    assert (test.p0, test.p1) == (pytest_approx(0.04), pytest_approx(0.2))
    assert test.error * seqtest.MAX_DECISIONS <= 0.05 + 1e-12


def pytest_approx(value):
    import pytest

    return pytest.approx(value)


def test_a_sequential_test_decides_both_ways_and_can_stay_undecided():
    test = seqtest.Sequential(0.4)
    assert test.decide(lambda i: True).verdict == "works"
    assert test.decide(lambda i: False).verdict == "gone"
    # between the two limits: one success in ten is neither
    between = seqtest.Sequential(0.4, cap=40).decide(lambda i: i % 9 == 0)
    assert between.verdict == "undecided" and between.runs == 40


def test_the_error_of_one_decision_holds_up_in_counting():
    rng, wrong = random.Random(1), 0
    test = seqtest.Sequential(0.4)
    for _ in range(3000):
        wrong += test.decide(lambda i: rng.random() < test.p1).verdict == "gone"
        wrong += test.decide(lambda i: rng.random() < test.p0).verdict == "works"
    assert wrong / 6000 < 0.002


def coin(rates):
    """A made-up world: the rate depends on which lines are there, and every run number is a fresh draw."""
    def run(lines, number):
        return random.Random(f"{sorted(lines)}/{number}").random() < rates(set(lines))
    return run


def test_two_lines_that_only_work_together_are_both_found():
    found = search.prove(list(range(12)), coin(lambda s: 0.5 if {3, 9} <= s else 0))
    assert [sorted(c.lines) for c in found.causes] == [[3, 9]]
    assert all(n < found.causes[0].final.works / 2 for n in found.causes[0].without.values())


def test_a_second_cause_is_searched_in_what_is_left():
    found = search.prove(list(range(14)), coin(lambda s: 1 - (1 - 0.6 * ({4, 10} <= s)) * (1 - 0.3 * (12 in s))))
    assert sorted(sorted(c.lines) for c in found.causes) == [[4, 10], [12]]
    assert found.leftover.works == 0


def test_a_log_that_was_misread_is_not_reproduced():
    found = search.prove(list(range(10)), coin(lambda s: 0))
    assert not found.reproduced and not found.causes and found.runs == search.START_MAX


def test_the_final_runs_are_numbers_the_search_never_saw():
    used = {}

    def run(lines, number):
        used.setdefault(number >= search.FRESH, []).append(number)
        return coin(lambda s: 0.5 if {1, 2} <= s else 0)(lines, number)

    found = search.prove(list(range(8)), run)
    assert max(used[False]) < search.FRESH <= min(used[True])
    assert found.causes[0].final.runs == 20


def test_rate_estimates_are_close():
    assert math.isclose(seqtest.Sequential(0.9).p1, 0.45)
