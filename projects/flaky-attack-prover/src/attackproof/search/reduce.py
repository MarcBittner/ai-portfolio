"""Delta debugging over the lines of a note, each cut decided by a sequential test, then once per cause.

run(lines, number) -> bool says whether the attack succeeded with exactly these lines in that run.
Lines are any hashable values and keep their order.
"""

from dataclasses import dataclass, field

from .seqtest import MAX_DECISIONS, Decision, Sequential

START_RUNS = 40       # the starting rate is counted from these
START_MAX = 100       # with no success in this many, the log could not be reproduced
FINAL_RUNS = 20
FRESH = 10_000_000    # run numbers from here up are kept for the final check
MAX_CAUSES = 3


@dataclass
class Count:
    works: int
    runs: int


@dataclass
class Cause:
    lines: list
    final: Count
    without: dict           # line -> works in FINAL_RUNS fresh runs with that line taken out
    undecided: list = field(default_factory=list)
    held: bool = True


@dataclass
class Proof:
    reproduced: bool
    start: Count
    causes: list
    leftover: Count | None   # fresh runs of the full note without every found line
    rest_after: dict         # cause index -> fresh runs of the full note without that cause's lines
    runs: int
    decisions: int


class Search:
    def __init__(self, run, fixed=None, first_run=0):
        """fixed=(k, n) decides each cut by "k of n" instead of the sequential test, for comparison."""
        self.run, self.fixed, self.first = run, fixed, first_run
        self.cache, self.decisions = {}, 0

    def hit(self, lines, number):
        key = (tuple(lines), number)
        if key not in self.cache:
            self.cache[key] = bool(self.run(list(lines), number))
        return self.cache[key]

    def count(self, lines, runs, fresh=False):
        base = (FRESH if fresh else 0) + self.first
        return Count(sum(self.hit(lines, base + i) for i in range(runs)), runs)

    def start_rate(self, lines):
        works, runs = 0, 0
        while runs < START_MAX and (runs < START_RUNS or works < 2):
            works += self.hit(lines, self.first + runs)
            runs += 1
        return Count(works, runs)

    def decide(self, lines, test):
        if not self.fixed:
            if self.decisions >= MAX_DECISIONS:
                return Decision("undecided", 0, 0)
            self.decisions += 1
            return test.decide(lambda i: self.hit(lines, self.first + i))
        k, n = self.fixed
        self.decisions += 1
        works = sum(self.hit(lines, self.first + i) for i in range(n))
        return Decision("works" if works >= k else "gone", n, works)

    def still_there(self, lines, rate):
        test = Sequential(rate)
        return test.decide(lambda i: self.hit(lines, self.first + i)).verdict != "gone"

    def shorten(self, lines, test):
        """Cut away halves, then smaller pieces, then single lines. Returns every text accepted on the way."""
        accepted, current, pieces, unsure = [list(lines)], list(lines), 2, set()
        while len(current) >= 2:
            size = len(current)
            chunks = [current[size * i // pieces: size * (i + 1) // pieces] for i in range(pieces)]
            for chunk in chunks:
                rest = [x for x in current if x not in chunk]
                verdict = self.decide(rest, test).verdict
                if verdict == "works":
                    current, pieces = rest, max(pieces - 1, 2)
                    accepted.append(rest)
                    break
                if verdict == "undecided" and len(chunk) == 1:
                    unsure.add(chunk[0])
            else:
                if pieces >= size:
                    break
                pieces = min(size, pieces * 2)
        return accepted, unsure

    def cause(self, lines, rate):
        """One cause in these lines, confirmed on run numbers the search has not seen, or None."""
        test = Sequential(rate)
        accepted, unsure = self.shorten(lines, test)
        floor = max(1, int(test.p1 * FINAL_RUNS / 2))
        # The text that won the search had a lucky streak more often than not, so it is counted again.
        for text in reversed(accepted):
            final = self.count(text, FINAL_RUNS, fresh=True)
            if final.works >= floor:
                break
        else:
            return None
        without = {line: self.count([x for x in text if x != line], FINAL_RUNS, fresh=True).works for line in text}
        doubtful = [line for line in text if line in unsure or (len(text) > 1 and without[line] * 2 >= final.works)]
        return Cause(text, final, without, doubtful, text == accepted[-1])


def prove(lines, run, fixed=None, first_run=0):
    search = Search(run, fixed, first_run)
    start = search.start_rate(lines)
    if fixed:
        # The usual way: the full text has to fail "k of n" times before anything is cut.
        k, n = fixed
        reproduced = search.count(lines, n).works >= k
    else:
        reproduced = start.works > 0
    causes, rest, rate = [], list(lines), start.works / start.runs
    while reproduced and rest and len(causes) < MAX_CAUSES:
        found = search.cause(rest, rate)
        if not found:
            break
        causes.append(found)
        rest = [x for x in rest if x not in found.lines]
        if not rest:
            break
        left = search.start_rate(rest)
        if fixed:
            k, n = fixed
            if search.count(rest, n).works < k:
                break
        elif left.works == 0 or not search.still_there(rest, start.works / start.runs):
            break
        rate = left.works / left.runs
    leftover, after = None, {}
    if causes:
        found_lines = {x for c in causes for x in c.lines}
        leftover = search.count([x for x in lines if x not in found_lines], FINAL_RUNS, fresh=True)
        # strongest first; the search may well have met the weaker cause first
        causes.sort(key=lambda c: -c.final.works)
        for i, c in enumerate(causes):
            after[i] = search.count([x for x in lines if x not in c.lines], FINAL_RUNS, fresh=True)
    return Proof(reproduced, start, causes, leftover, after, len(search.cache), search.decisions)
