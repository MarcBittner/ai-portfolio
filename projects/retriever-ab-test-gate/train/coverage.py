"""How often does the 95 % interval hold the true lift? Draws 100 new logs from the same feed and counts.

Run from the project folder: python train/coverage.py
"""
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import world as w

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))
from retrievalgate import abtest, estimate, feed, verdict

LOGS, DEPTH, SMALLEST, HARM = 100, 100, 0.03, 0.02
DAYS = feed.INFO["log_days"]
share = {}


def prepare():
    sample, seen = w.make_world(), np.zeros((w.PEOPLE, w.POSTS), bool)
    saves, _ = w.write_log(sample, seen, feed.INFO["train_days"], np.random.default_rng(1))
    seen[saves[:, 1].astype(int), saves[:, 2].astype(int)] = True
    share["show"] = w.show_chance(sample, seen)
    share["save"] = share["show"] * w.save_chance(sample, np.arange(w.PEOPLE))


def one(seed: int) -> list:
    count = np.random.default_rng(1000 + seed).binomial(DAYS, share["save"])
    who, post = (np.repeat(x, count[count > 0]) for x in np.nonzero(count))
    weight = 1 / share["show"][who, post]
    slot = {(k, m): (feed.serve(k, m, DEPTH)[1][who] == post[:, None]).any(1) * 1.0
            for k in ("production", *feed.RUNS) for m in (False, True)}
    now = slot["production", False]
    out = []
    for key in feed.RUNS:
        for beside in (False, True):
            lift = estimate.ratio(who, (slot[key, beside] - now) * weight, now * weight)
            true = abtest.endless(key, beside, DEPTH)
            answer = verdict.decide(lift, DAYS, SMALLEST, HARM).answer
            out.append((lift.low <= true <= lift.high, answer == "test" and true < SMALLEST,
                        answer == "stop" and true >= SMALLEST))
    return out


if __name__ == "__main__":
    with ProcessPoolExecutor(min(4, os.cpu_count() or 1), initializer=prepare) as pool:
        seen = np.array([x for log in pool.map(one, range(LOGS)) for x in log])
    result = {"logs": LOGS, "readings": len(seen), "held": int(seen[:, 0].sum()),
              "tested_without_gain": int(seen[:, 1].sum()), "stopped_with_gain": int(seen[:, 2].sum())}
    (feed.DATA / "coverage.json").write_text(json.dumps(result) + "\n")
    print(result)
