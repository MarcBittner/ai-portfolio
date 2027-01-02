"""Sixty practice releases, each on its own made-up market, half of them harmful to one kind of car.

    python -m scripts.practice batch OUT_DIR FIRST LAST   train releases FIRST..LAST, one result file each
    python -m scripts.practice merge OUT_DIR              write the answers, then the sums, for the page to check

The answer for a release is measured here on 100,000 fresh cars that the check never sees.
"""

import datetime as dt
import json
import sqlite3
import sys
from pathlib import Path

import numpy as np

from market.make_market import KINDS, Market, to_db
from scripts.build import OUT
from training import data as sales
from training import model as models

BAD = ["old sales of one kind whose price level moved", "one seller's miles recorded in kilometers",
       "condition grade missing for one kind", "one kind hardly present in the new training data"]
GOOD = ["another random seed", "more trees", "a useful new input", "a small kind that only looks worse by chance"]
SETTINGS = {"num_leaves": 31, "min_data_in_leaf": 20, "rounds": 600}
TRUTH = Path(__file__).parent / "practice_truth.json"
HELD_OUT_EVERY = 3  # releases 3, 6, 9, ... were put away until the end


def plan(number):
    """Odd numbers are meant to be harmful, even ones harmless."""
    bad = number % 2 == 1
    turn = (number - 1) // 2
    what = (BAD if bad else GOOD)[turn % 4]
    return bad, what, turn % 8, 1 + (turn // 4) % 4 / 3  # kind, strength from 1 to 2


def release(number):
    bad, what, kind, strength = plan(number)
    name = KINDS[kind]
    rng = np.random.default_rng(9000 + number)
    moved = (kind, 14, 22, 0.012 * strength) if what == BAD[0] else False
    market = Market(5000 + number, moved=moved, trim_effect=0.07 if what == GOOD[2] else 0.0)
    if what == BAD[1]:  # a large fleet seller that mostly sells this kind
        market.seller_share *= 1 - 0.09 * strength
        market.seller_share[0] += 0.09 * strength
        market.seller_mix[0] = np.full(8, 0.01)
        market.seller_mix[0][kind] = 0.93
    if what == GOOD[3]:
        share = market.seller_mix[:, kind] * 0.65
        market.seller_mix *= ((1 - share) / (1 - market.seller_mix[:, kind]))[:, None]
        market.seller_mix[:, kind] = share

    until = sales.CUT + dt.timedelta(28)
    con = to_db(market.sales(6000 + number))
    train = sales.read(con, sales.CUT - dt.timedelta(730), sales.CUT, held_from=sales.CUT)
    test = sales.read(con, sales.CUT, until)
    fresh = sales.read(to_db(market.sales(7000 + number, train_n=0, test_n=100_000, twice=0)), sales.CUT, until)
    recent = train["days_old"] <= models.HISTORY_DAYS["present"]
    old = models.fit(take(train, recent), "present", SETTINGS)

    keep = np.ones(len(recent), bool)
    inputs, seed, settings = sales.INPUTS, 7, SETTINGS
    change = None
    if what == BAD[1]:
        def change(data):
            return dict(data, miles=np.where(data["seller"] == 1, data["miles"] * 1.609, data["miles"]))
    elif what == BAD[2]:
        def change(data):
            return dict(data, grade=np.where(data["kind"] == name, np.nan, data["grade"]))
    elif what == BAD[3]:
        keep = (train["kind"] != name) | (rng.random(len(recent)) < 0.02 / strength)
    elif what == GOOD[0]:
        seed = 100 + number
    elif what == GOOD[1]:
        settings = dict(SETTINGS, rounds=1000)
    elif what == GOOD[2]:
        inputs = [*sales.INPUTS, "trim"]
    elif what == GOOD[3]:
        keep = (train["kind"] != name) | recent
        seed = 100 + number
    new_train = take(train, keep)
    # A seller who switches to kilometers does so at scoring time; a lost grade is lost in training too.
    new = models.fit(change(new_train) if what == BAD[2] else new_train, "present", settings, inputs=inputs, seed=seed)

    def misses(data):
        scored = change(data) if change else data
        return models.miss(old.predict(data), data["price"]), models.miss(new.predict(scored), data["price"])

    old_fresh, new_fresh = misses(fresh)
    truth = {k: float((new_fresh - old_fresh)[fresh["kind"] == k].mean()) for k in KINDS}
    worst = max(truth, key=truth.get)
    old_test, new_test = misses(test)
    sums = {}
    for kind_, seller, a, b in zip(test["kind"].tolist(), test["seller"].tolist(), old_test, new_test, strict=True):
        cell = sums.setdefault((kind_, seller), [0, 0.0, 0.0])
        cell[0] += 1
        cell[1] += float(a)
        cell[2] += float(b)
    return {"release_no": number, "what": what, "meant_bad": bad, "true_worst": truth[worst], "worst_kind": worst,
            "truth": truth, "sums": [[k, s, *v] for (k, s), v in sorted(sums.items())]}


def take(data, rows):
    return {name: values[rows] for name, values in data.items()}


def merge(folder):
    results = sorted((json.loads(p.read_text()) for p in Path(folder).glob("release_*.json")),
                     key=lambda r: r["release_no"])
    answers = [{"release_no": r["release_no"], "what": r["what"], "held_out": r["release_no"] % HELD_OUT_EVERY == 0,
                "bad": r["true_worst"] > 0.5, "true_worst": round(r["true_worst"], 3), "worst_kind": r["worst_kind"]}
               for r in results]
    TRUTH.write_text(json.dumps(answers, indent=1) + "\n")  # the answers are on disk before any check runs
    con = sqlite3.connect(OUT)
    con.execute("DELETE FROM practice")
    con.execute("DELETE FROM practice_sums")
    for a, r in zip(answers, results, strict=True):
        con.execute("INSERT INTO practice VALUES (?, ?, ?, ?, ?, ?)", (a["release_no"], a["what"], a["held_out"],
                    a["bad"], a["true_worst"], a["worst_kind"]))
        con.executemany("INSERT INTO practice_sums VALUES (?, ?, ?, ?, ?, ?)",
                        [(a["release_no"], *row) for row in r["sums"]])
    con.commit()
    con.execute("VACUUM")
    con.close()


def main():
    command, folder = sys.argv[1], Path(sys.argv[2])
    if command == "merge":
        merge(folder)
        return
    folder.mkdir(parents=True, exist_ok=True)
    for number in range(int(sys.argv[3]), int(sys.argv[4]) + 1):
        target = folder / f"release_{number:02d}.json"
        if not target.exists():
            result = release(number)
            target.write_text(json.dumps(result))
            print(number, result["what"], result["meant_bad"], result["worst_kind"], round(result["true_worst"], 2),
                  flush=True)


if __name__ == "__main__":
    main()
