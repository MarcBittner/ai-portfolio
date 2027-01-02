"""Sets both alarms on the 100 setting days to the same promise. Writes data/limits.json.

The promise: all five kinds together raise an alarm on at most 1 of 30 good days.
"""

import json
import statistics
import sys
from collections import deque

from swapalarm import days, detector, replay
from swapalarm.store import DATA

MIN_SCORES = [1, 2, 3, 4, 5, 6, 8, 10, 12, 15, 18, 20, 25, 30, 35, 40, 50, 60, 80, 100]


def allowed_limit(maxima: list, false_days: int) -> float:
    """The smallest limit that only `false_days` of these days rise above."""
    return sorted(maxima, reverse=True)[false_days]


def hour_excess(scored, usual) -> list:
    """For one day: by number of scores in the window, the highest wrong share above usual."""
    recent = {k: deque() for k in usual}
    wrongs = dict.fromkeys(usual, 0)
    best = [-1.0] * (MIN_SCORES[-1] + 1)
    for t, kind, wrong in scored:
        last = recent[kind]
        last.append((t, wrong))
        wrongs[kind] += wrong
        while last[0][0] <= t - detector.WINDOW:
            wrongs[kind] -= last.popleft()[1]
        n = min(len(last), MIN_SCORES[-1])
        best[n] = max(best[n], wrongs[kind] / len(last) - usual[kind])
    for n in range(len(best) - 2, -1, -1):
        best[n] = max(best[n], best[n + 1])
    return best


def delays(drop_days, per_20, alarm) -> list:
    """Hours from the start of the drop to the alarm on the dropped kind, for the days it was noticed."""
    out = []
    for d in drop_days:
        kind, _, hour = d.drop
        t = alarm(d.scored(per_20)).get(kind)
        if t is not None and t >= hour * 3600:
            out.append((t - hour * 3600) / 3600)
    return out


def main(shares):
    usual = replay.usual_shares()
    every = days.load("set")
    good = [d for d in every if d.drop is None]
    bad = [d for d in every if d.drop]
    false_days = len(good) // 30
    path = DATA / "limits.json"
    limits = json.loads(path.read_text()) if path.exists() else {}
    for per_20 in shares:
        scored = [d.scored(per_20) for d in good]
        highest = [max(v for s in detector.watch(x, usual, float("inf")).series.values() for _, v in s) for x in scored]
        cusum = allowed_limit(highest, false_days)
        excess = [hour_excess(x, usual) for x in scored]
        best = None
        for m in MIN_SCORES:
            gap = round(allowed_limit([e[m] for e in excess], false_days) + 1e-6, 6)
            found = delays(bad, per_20, lambda s, g=gap, n=m: detector.simple(s, usual, g, n))
            rank = (len(found), -statistics.median(found) if found else 0)
            if best is None or rank > best[0]:
                best = (rank, {"gap": gap, "min_scores": m})
        limits[str(per_20)] = {"cusum": round(cusum + 1e-6, 6), "simple": best[1]}
        path.write_text(json.dumps(limits, indent=1, sort_keys=True) + "\n")
        print(per_20, limits[str(per_20)], flush=True)


if __name__ == "__main__":
    main([int(a) for a in sys.argv[1:]] or [1, 2, 5, 20])
