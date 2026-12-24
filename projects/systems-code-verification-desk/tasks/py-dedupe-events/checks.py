import sys

from solution import dedupe


class Event:
    compared = 0

    def __init__(self, n):
        self.n = n

    def __hash__(self):
        return hash(self.n)

    def __eq__(self, other):
        Event.compared += 1
        return self.n == other.n


if sys.argv[1] == "unit":
    ok = dedupe([3, 1, 3, 2, 1]) == [3, 1, 2] and dedupe([]) == [] and dedupe(["a", "a"]) == ["a"]
    print("3 assertions passed" if ok else "FAIL: wrong output")
    sys.exit(0 if ok else 1)

# Counting comparisons gives the same verdict on a fast and a slow machine.
n = 4000
out = dedupe([Event(i) for i in range(n)])
budget = 3 * n
print(f"{n} distinct events: {Event.compared:,} comparisons, budget {budget:,}")
sys.exit(0 if len(out) == n and Event.compared <= budget else 1)
