"""The release rule of RULE.md, on a list of right/not right per question."""
from dataclasses import dataclass

STOPS_ALONE = ("b", "d", "e")


@dataclass
class Outcome:
    released: bool
    worse: list
    stopping: list  # kinds that stop the release
    right_before: int
    right_now: int


def compare(before: dict, now: dict) -> Outcome:
    worse = sorted((q for q in before
                    if all(before[q]) and sum(not r for r in now[q]) >= (2 if len(now[q]) >= 3 else 1)),
                   key=lambda q: (q[0], int(q[1:])))
    stopping = [k for k in "abcde"
                if sum(q[0] == k for q in worse) >= (1 if k in STOPS_ALONE else 2)]
    return Outcome(not stopping, worse, stopping, sum(all(r) for r in before.values()),
                   sum(all(r) for r in now.values()))
