"""Writes the invented ledger. True effects are drawn first, then every test is a random count of orders.

Run from the project folder: python tools/make_sample.py
Count how often other draws pass the release check: PYTHONPATH=src python tools/make_sample.py --seeds 40
"""
import csv
import json
import sys
import tempfile
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

import numpy as np

SEED = 5
OUT = Path(__file__).parents[1] / "src/testlearning/sample"
VERTICALS = ["Home", "Fashion", "Outdoor", "Beauty"]
# play: (average true effect, share of visitors who see it, days to build, {vertical: extra effect})
PLAYS = {
    "Delivery date on product page": (.045, .55, 6, {"Home": .02}),
    "Countdown timer on product page": (-.005, .55, 2, {"Beauty": .02}),
    "Reviews beside the buy button": (.03, .55, 4, {"Beauty": .03}),
    "Guest checkout first": (.04, .12, 9, {}),
    "Free shipping bar in cart": (.02, .2, 3, {"Home": -.03}),
    "Sticky buy button on mobile": (.015, .4, 4, {}),
    "Size guide beside size picker": (.02, .55, 7, {"Fashion": .05, "Home": -.01}),
    "Fewer fields in checkout": (.03, .12, 8, {}),
    "Matching items in cart": (-.01, .2, 5, {"Fashion": .02}),
    "Pictures in search suggestions": (.01, .25, 10, {}),
}


def main(seed=SEED, out=OUT):
    rng = np.random.default_rng(seed)
    stores = {}
    for v in VERTICALS:
        for i in range(1, 4):
            stores[f"{v} {i}"] = {
                "vertical": v, "monthly_visitors": int(rng.integers(12, 90)) * 10_000,
                "conversion": round(float(rng.uniform(.018, .042)), 4), "order_value": int(rng.integers(45, 160)),
                "shared": f"{v} {i}" not in ("Outdoor 3", "Beauty 2")}
    stores["Home 1"].update(monthly_visitors=420_000, conversion=.026, order_value=118, shared=True)
    effect = {(p, s): spec[0] + spec[3].get(d["vertical"], 0) + float(rng.normal(0, .02))
              for p, spec in PLAYS.items() for s, d in stores.items()}
    rows, start = [], date(2025, 1, 6)

    def run(play, store, n, bad_split=False):
        d = stores[store]
        a, b = (int(x) for x in rng.multinomial(n, [.5, .5]))
        oa = int(rng.binomial(a, d["conversion"]))
        ob = int(rng.binomial(b, min(.9, d["conversion"] * np.exp(effect[play, store]))))
        if bad_split:  # version B's tag loads late, so people who leave at once are never counted
            b = int(b * float(rng.uniform(.86, .92)))
        return a, oa, b, ob

    pairs = [(p, s) for p in PLAYS for s in stores if s != "Home 1"]
    rng.shuffle(pairs)
    for i, (p, s) in enumerate(pairs[:62]):
        n = int(stores[s]["monthly_visitors"] * PLAYS[p][1] * rng.uniform(1.6, 3.2))
        broken = i % 12 == 5
        early = i % 11 == 7
        ran = int(n * rng.uniform(.4, .7)) if early else n
        rows.append([start + timedelta(days=11 * i + int(rng.integers(0, 6))), s, stores[s]["vertical"], p, "log",
                     stores[s]["shared"], n, *run(p, s, ran, broken)])
    # The store on the first screen has run a few tests of its own.
    for i, p in enumerate(["Free shipping bar in cart", "Sticky buy button on mobile", "Matching items in cart"]):
        n = int(420_000 * PLAYS[p][1] * 2)
        rows.append([start + timedelta(days=200 + 150 * i), "Home 1", "Home", p, "log", True, n, *run(p, "Home 1", n)])
    # Case studies: many small tests are run, and only the clear winners are written up.
    wanted = {"Countdown timer on product page": 4, "Matching items in cart": 2, "Pictures in search suggestions": 2}
    for p, k in wanted.items():
        while k:
            s = str(rng.choice([x for x in stores if x != "Home 1"]))
            n = int(rng.integers(8, 20)) * 1000
            a, oa, b, ob = run(p, s, n)
            y = np.log((ob / b) / (oa / a))
            if oa >= 30 and y > 1.96 * np.sqrt(1 / oa + 1 / ob):
                k -= 1
                rows.append([start + timedelta(days=int(rng.integers(10, 640))), s, stores[s]["vertical"], p,
                             "case_study", stores[s]["shared"], n, a, oa, b, ob])
    rows.sort(key=lambda r: (r[0], r[1], r[3]))
    out.mkdir(exist_ok=True)
    with open(out / "ledger.csv", "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow("test_id ended store vertical play source shared planned_visitors "
                   "visitors_a orders_a visitors_b orders_b".split())
        for i, r in enumerate(rows, 1):
            w.writerow([f"T{i:03}", r[0].isoformat(), *r[1:5], "yes" if r[5] else "no", *r[6:]])
    (out / "stores.json").write_text(json.dumps({
        "stores": stores,
        "plays": {p: {"exposure": s[1], "build_days": s[2]} for p, s in PLAYS.items()}}, indent=1) + "\n")
    return effect


def try_seeds(n):
    from testlearning import gate
    from testlearning.learn import Rules
    from testlearning.ledger import parse
    verdicts = Counter()
    with tempfile.TemporaryDirectory() as d:
        for seed in range(1, n + 1):
            main(seed, Path(d))
            verdicts[gate.decide(gate.replay(parse((Path(d) / "ledger.csv").read_text()), Rules()))["verdict"]] += 1
    return dict(verdicts)


if __name__ == "__main__":
    if sys.argv[1:2] == ["--seeds"]:
        print(try_seeds(int(sys.argv[2])))
    else:
        main()
