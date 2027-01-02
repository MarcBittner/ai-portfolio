"""Wald's sequential probability ratio test: run again until the evidence suffices, or the cap is hit."""

import math
from dataclasses import dataclass

# One search takes at most this many decisions, so each may err in 0.05/100 of cases. The chance that any
# of them is wrong is then at most about 5 in 100 (the errors are added up, Bonferroni's way).
MAX_DECISIONS = 100
TOTAL_ERROR = 0.05
STILL_WORKS = 0.5   # "still works": at least this share of the starting rate
GONE = 0.1          # "no longer works": at most this share of it
CAP = 250


@dataclass(frozen=True)
class Decision:
    verdict: str  # "works", "gone" or "undecided"
    runs: int
    works: int


class Sequential:
    def __init__(self, start_rate, cap=CAP, error=TOTAL_ERROR / MAX_DECISIONS):
        rate = min(max(start_rate, 0.01), 0.99)
        self.p0, self.p1, self.cap, self.error = GONE * rate, STILL_WORKS * rate, cap, error
        self.up = math.log((1 - error) / error)
        self.win = math.log(self.p1 / self.p0)
        self.miss = math.log((1 - self.p1) / (1 - self.p0))

    def decide(self, run):
        """run(i) -> bool for the i-th try, counted from 0."""
        score, works = 0.0, 0
        for i in range(self.cap):
            hit = run(i)
            works += hit
            score += self.win if hit else self.miss
            if abs(score) >= self.up:
                return Decision("works" if score > 0 else "gone", i + 1, works)
        return Decision("undecided", self.cap, works)
