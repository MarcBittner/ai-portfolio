"""What an auditor's sample will find, worked out exactly instead of guessed."""

from dataclasses import dataclass
from math import ceil, comb


def none_drawn(population: int, failures: int, sample: int) -> float:
    """Chance that a random sample without replacement holds none of the failures."""
    if failures > population:
        return 0.0
    return comb(population - failures, sample) / comb(population, sample)


def one_drawn(population: int, failures: int, sample: int) -> float:
    if failures == 0 or sample == 0:
        return 0.0
    return failures * comb(population - failures, sample - 1) / comb(population, sample)


def sample_size(population: int, largest: int) -> int:
    """`largest` from 250 records on, a tenth below that, at least 5, and never more than there are."""
    if population >= 250:
        size = largest
    else:
        size = min(largest, max(5, ceil(population / 10)))
    return min(size, population)


@dataclass(frozen=True)
class Outcome:
    clean: float  # the sample shows no failure
    noted: float  # one failure, and a second sample of the same size shows no more
    fails: float  # a second failure turns up, or no record is left for a second sample


def outcome(population: int, failures: int, sample: int) -> Outcome:
    if population == 0:
        return Outcome(1.0, 0.0, 0.0)
    clean = none_drawn(population, failures, sample)
    left = population - sample
    again = none_drawn(left, failures - 1, min(sample, left)) if failures and clean < 1 else 1.0
    noted = one_drawn(population, failures, sample) * again if left else 0.0
    return Outcome(clean, noted, max(0.0, 1.0 - clean - noted))
