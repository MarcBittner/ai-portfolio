"""How often is the desk itself wrong? Draws periods with a known truth: python -m latelabel.selfcheck [runs]"""
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace

from .monitor import Settings, review
from .sample import MODELS, TODAY, draw


def verdicts(model, runs, healthy, tolerance=0.25):
    count = Counter()
    for seed in range(1000, 1000 + runs):
        m = replace(model, seed=seed, **({"change_weeks": 0} if healthy else {}))
        r = review(draw(m), Settings(TODAY, TODAY, 8, tolerance, m.window))
        count[r["verdict"]["action"]] += 1
        count["plain alarm"] += r["plain"]["alarm"]
    return count


def job(args):
    model, runs, healthy = args
    return f"  {model.id:10} {dict(verdicts(model, runs, healthy))}"


if __name__ == "__main__":
    runs = int(sys.argv[1]) if len(sys.argv) > 1 else 200
    healthy = [(m, runs, True) for m in MODELS]
    changed = [(m, runs, False) for m in MODELS if m.change_weeks]
    with ProcessPoolExecutor() as pool:
        lines = list(pool.map(job, healthy + changed))
    print("Nothing changed:", *lines[:len(healthy)], sep="\n")
    print("With the change built into the sample:", *lines[len(healthy):], sep="\n")
