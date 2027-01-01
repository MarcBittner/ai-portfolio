"""First, naive reading, kept only until the test that it fails is seen to fail."""

from formstart.data import GROUPS


def decide(today, pilot, done="nothing"):
    def average(cases):
        days = [c.shipped for c in cases if c.shipped is not None]
        return sum(days) / len(days)

    answer = "start" if average(pilot) < average(today) else "hold"
    return {g: answer for g in GROUPS}
