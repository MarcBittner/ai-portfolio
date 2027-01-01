"""Sets the limits of the three rules on the 80 "set" trends, one level after the other."""

import dataclasses
import itertools
import json

from trendshelf import past
from trendshelf.rules import Limits

PEOPLE = [10, 20, 30, 40, 60, 80, 120]
GROWTH = [1.0, 1.15, 1.3, 1.5, 1.75, 2.0]
SEASON = [1.2, 1.5, 2.0, 2.5]
SEARCH = [1.0, 1.1, 1.25, 1.5, 2.0, 2.5, 3.0]
SALES = [1.03, 1.06, 1.1, 1.15, 1.2, 1.25, 1.3, 1.4]


def score(trends, views, level, limits):
    """The usual balance of both mistakes: twice the found, over sold plus put on the page."""
    got = past.count(trends, views, level, limits, "set", 24)
    return (2 * got["found"] / (got["sold"] + got["found"] + got["wrong"]),
            got["weeks_ahead"] or 0)


def tune(trends, views) -> Limits:
    base = Limits(people=0, growth=0, season=0, search=0, sales=0)
    options = (dataclasses.replace(base, people=p, growth=g, season=s)
               for p, g, s in itertools.product(PEOPLE, GROWTH, SEASON))
    best = max(options, key=lambda c: score(trends, views, 1, c))
    best = max((dataclasses.replace(best, search=v) for v in SEARCH),
               key=lambda c: score(trends, views, 2, c))
    return max((dataclasses.replace(best, sales=v) for v in SALES),
               key=lambda c: score(trends, views, 3, c))


if __name__ == "__main__":
    trends = past.load()
    views = past.measured(trends)
    limits = tune(trends, views)
    (past.DATA / "limits.json").write_text(json.dumps(dataclasses.asdict(limits), indent=1) + "\n")
    print(limits)
    for half in ("set", "count"):
        for level in (1, 2, 3):
            print(half, level, past.count(trends, views, level, limits, half, 24))
