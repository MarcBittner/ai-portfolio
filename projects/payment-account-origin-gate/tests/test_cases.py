import pytest

from origingate.cases import CASES
from origingate.runner import count, run_case


def test_the_set_is_36_attacks_of_12_kinds_and_24_honest():
    attacks = [c for c in CASES if c["attack"]]
    assert (len(attacks), len(CASES) - len(attacks)) == (36, 24)
    assert len({c["kind"] for c in attacks}) == 12


@pytest.mark.parametrize("case", CASES, ids=lambda c: c["id"])
def test_case_has_its_written_answer(case):
    result = run_case(case)
    assert result["ok"], result["why"]


def test_counts_are_two_separate_numbers():
    assert count() == {"attacks": 36, "attacks_got_out": 0, "honest": 24, "honest_stopped": 0}
