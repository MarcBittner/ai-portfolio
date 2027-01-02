"""Makes the sales, tunes and trains the four versions before the cut, and only then opens the test weeks.

    python -m scripts.build          (about five minutes on one core; replaces src/shipcheck/data/results.sqlite)
"""

import datetime as dt
import hashlib
import json
import sqlite3
from pathlib import Path

import numpy as np

from market.make_market import Market, to_db
from scripts.results import SCHEMA
from training import data as sales
from training import model as models

SEED = 2027
OUT = Path(__file__).parent.parent / "src" / "shipcheck" / "data" / "results.sqlite"
VERSIONS = ["present", "c1", "c2", "c3"]


def resample_by_seller(seller, kind, difference, draws=2000):
    """The range of each kind's mean difference when whole sellers are drawn again, as a second opinion."""
    rng = np.random.default_rng(1)
    ids, index = np.unique(seller, return_inverse=True)
    picks = rng.multinomial(len(ids), np.full(len(ids), 1 / len(ids)), size=draws)
    ranges = {}
    for name in ["all", *sorted(set(kind.tolist()))]:
        rows = np.ones(len(kind), bool) if name == "all" else kind == name
        total = np.bincount(index[rows], weights=difference[rows], minlength=len(ids))
        cars = np.bincount(index[rows], minlength=len(ids))
        means = (picks @ total) / (picks @ cars)
        ranges[name] = [float(q) for q in np.quantile(means, [0.025, 0.975])]
    return ranges


def main():
    market = Market(SEED)
    con = to_db(market.sales(SEED + 1))

    # Step 1 and 2: tune, then train, on sales before the cut. Nothing here reads a test week.
    fitted, tuned = {}, {}
    for version in VERSIONS:
        params, score = models.tune(con, version)
        train = models.training_set(con, version, sales.CUT)
        fitted[version] = models.fit(train, version, params)
        tuned[version] = dict(params, tune_miss=score, trained_on=len(train["price"]))
        print(version, tuned[version], flush=True)

    # Step 3: the four versions are fixed. Open the four weeks.
    test = sales.read(con, sales.CUT, sales.CUT + dt.timedelta(28))
    out = sqlite3.connect(OUT.with_suffix(".new"))
    out.executescript(SCHEMA)
    names = ["sale_id", "sold_on", "seller", "kind", "model_line", "age_years", "miles", "grade", "drive", "region",
             "seller_type", "warning_lights", "body_damage", "mechanical_damage", "frame_damage", "price"]
    out.executemany(f"INSERT INTO test_cars VALUES ({','.join('?' * len(names))})",
                    zip(*(test[n].tolist() for n in names), strict=True))
    predictions, digest = {}, hashlib.sha256()
    for version, model in fitted.items():
        predictions[version] = model.predict(test)
        digest.update(predictions[version].tobytes())
        contributions = model.contributions(test)
        out.executemany(
            f"INSERT INTO prices VALUES ({','.join('?' * 16)})",
            [(int(car), version, float(price), float(row[-1]), *map(float, row[:-1]))
             for car, price, row in zip(test["sale_id"], predictions[version], contributions, strict=True)])
    old_miss = models.miss(predictions["present"], test["price"])
    ranges = {
        choice: resample_by_seller(test["seller"], test["kind"],
                                   models.miss(predictions[f"c{choice}"], test["price"]) - old_miss)
        for choice in "123"
    }
    meta = {
        "tuned": tuned, "resampled": ranges, "old_share": {v: m.old_share for v, m in fitted.items()},
        "inputs": sales.INPUTS, "sales": len(con.execute("SELECT 1 FROM sales").fetchall()),
        "test_cars": len(test["price"]), "sellers": len(set(test["seller"].tolist())),
        "predictions_sha256": digest.hexdigest(),
    }
    out.executemany("INSERT INTO meta VALUES (?, ?)", [(k, json.dumps(v)) for k, v in meta.items()])
    out.commit()
    out.close()
    OUT.with_suffix(".new").replace(OUT)
    print("predictions", meta["predictions_sha256"], flush=True)


if __name__ == "__main__":
    main()
