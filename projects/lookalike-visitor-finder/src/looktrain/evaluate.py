"""The test. Settings and the rule are chosen on the visitors for choosing; the visitors to ask about come last.

    python -m looktrain.evaluate choose     after the five settings are trained (seed 1)
    python -m looktrain.evaluate test       after seeds 1, 2 and 3 of the chosen setting
"""

import hashlib
import json
import sys
from pathlib import Path

import numpy as np

from lookfinder import count, engine, net, score, world
from looktrain import prepare

PACKAGE = Path(engine.__file__).resolve().parent
RESULTS = PACKAGE / "results"
TESTS = Path(__file__).resolve().parents[2] / "tests"
AMOUNTS = ("3", "10", "all")
SEEDS = (1, 2, 3)
POOL = 4000
STARTS = (1, 4, 8, 11, 16, 25, None)


def trained(name, seed):
    from looktrain import train

    with np.load(train.CHECKPOINTS / f"{name}-{seed}.npz", allow_pickle=False) as f:
        assert int(f["done"]) == train.SETTINGS[name]["steps"], f"{name}-{seed} has not finished"
        return {k[2:]: f[k] for k in f.files if k.startswith("w/")}


def per_visitor(vectors, queries, candidates, amount):
    """Hits for each query with this much of it known."""
    did = np.array([v["did"] for v in queries])
    histories = [engine.known(v["views"], amount) for v in queries]
    idx, _ = score.nearest(vectors(histories), candidates[0])
    return score.hits(did, candidates[1], idx)


def methods(idf, settings, weights, pool):
    did = np.array([v["did"] for v in pool])
    counted = (lambda h: np.stack([count.vector(x, idf, settings) for x in h]),
               (count.matrix(pool, idf, settings), did))
    learned = lambda w: (lambda h: net.encode(w, h), (net.encode(w, [v["views"] for v in pool]), did))
    return counted, [learned(w) for w in weights]


def choose():
    from looktrain import train

    sets = world.build()
    idf = count.fit_idf(sets["train"])
    settings = json.loads((RESULTS / "count.json").read_text())["chosen"]
    queries = [v for v in sets["choose"] if v["did"]]
    pool = sets["train"][:POOL]
    tried = []
    for name in sorted(train.SETTINGS):
        _, (model,) = methods(idf, settings, [trained(name, 1)], pool)
        per = {a: round(float(per_visitor(model[0], queries, model[1], a).mean()), 3) for a in AMOUNTS}
        tried.append({"name": name, "settings": train.SETTINGS[name], "score": per,
                      "mean": round(sum(per.values()) / 3, 3)})
        print(tried[-1])
    best = max(tried, key=lambda t: t["mean"])
    (RESULTS / "model.json").write_text(json.dumps({"chosen": best["name"], "tried": tried}, indent=1) + "\n")


def compare(count_hits, model_hits, random):
    """model_hits: one row for each seed. The range is of the visitor-by-visitor difference."""
    difference = model_hits.mean(0) - count_hits
    low, high = score.resample_range(difference)
    return {
        "visitors": len(count_hits),
        "count": round(float(count_hits.mean()), 2),
        "model": round(float(model_hits.mean()), 2),
        "random": round(float(random.mean()), 2),
        "seeds": [round(float(row.mean()), 2) for row in model_hits],
        "difference": round(float(difference.mean()), 2),
        "range": [round(low, 2), round(high, 2)],
        "verdict": "model" if low > 0 else "count" if high < 0 else "same",
    }


def apply_rule(starts, pages, rare, count_hits, model_hits):
    first = np.array([starts["rare" if r else "common"] or 10**9 for r in rare])
    return np.where(pages >= first, model_hits, count_hits)


def rows(queries, counted, model, seen):
    """Every query with 3, 10 and all pages known, one after another."""
    out = {k: [] for k in ("pages", "rare", "count", "model")}
    for a in AMOUNTS:
        histories = [engine.known(v["views"], a) for v in queries]
        out["pages"] += [len(h) for h in histories]
        out["rare"] += [engine.is_rare(h, seen) for h in histories]
        out["count"] += per_visitor(counted[0], queries, counted[1], a).tolist()
        out["model"] += per_visitor(model[0], queries, model[1], a).tolist()
    return {k: np.array(v) for k, v in out.items()}


def choose_rule(r):
    starts = {}
    for key, mask in (("common", ~r["rare"]), ("rare", r["rare"])):
        value = {
            s: np.where(r["pages"][mask] >= (s or 10**9), r["model"][mask], r["count"][mask]).mean() for s in STARTS
        }
        # On a tie the later start wins: the count is cheaper.
        starts[key] = max(reversed(STARTS), key=value.get)
    return starts


def test():
    sets = world.build()
    data = prepare.page_data(sets)
    idf, seen = data["idf"], data["seen"]
    counts = json.loads((RESULTS / "count.json").read_text())
    models = json.loads((RESULTS / "model.json").read_text())
    weights = [trained(models["chosen"], seed) for seed in SEEDS]

    # The rule, on the visitors for choosing, with the weights the page ships (seed 1).
    counted, (first,) = methods(idf, counts["chosen"], weights[:1], sets["train"][:POOL])
    starts = choose_rule(rows([v for v in sets["choose"] if v["did"]], counted, first, seen))

    # Once, on the visitors to ask about.
    queries = [v for v in sets["ask"] if v["did"]]
    did = np.array([v["did"] for v in queries])
    counted, learned = methods(idf, counts["chosen"], weights, sets["find"])
    random = score.at_random(did, counted[1][1])
    by_amount = {}
    rare_parts = {"count": [], "model": [], "random": []}
    for a in AMOUNTS:
        c = per_visitor(counted[0], queries, counted[1], a)
        m = np.stack([per_visitor(x[0], queries, x[1], a) for x in learned])
        by_amount[a] = compare(c, m, random)
        if a == "all":
            rare = np.array([engine.is_rare(v["views"], seen) for v in queries])
            rare_parts = compare(c[rare], m[:, rare], random[rare])
    r = rows(queries, counted, learned[0], seen)
    ruled = apply_rule(starts, r["pages"], r["rare"], r["count"], r["model"])
    rule = {
        "from_pages": starts,
        "rule": round(float(ruled.mean()), 3),
        "always_count": round(float(r["count"].mean()), 3),
        "always_model": round(float(r["model"].mean()), 3),
        "over_count_range": [round(x, 3) for x in score.resample_range((ruled - r["count"]).reshape(3, -1).mean(0))],
    }
    out = {
        "generator_sha256": hashlib.sha256(Path(world.__file__).read_bytes()).hexdigest(),
        "asked": len(queries),
        "set_sizes": dict(world.SETS),
        "test": {**by_amount, "rare": rare_parts},
        "rule": rule,
        "count": counts,
        "model": models,
        "weights_in_model": int(sum(x.size for x in weights[0].values())),
    }
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / "results.json").write_text(json.dumps(out, indent=1) + "\n")
    np.savez_compressed(PACKAGE / "data" / "model.npz", **weights[0])
    np.savez_compressed(PACKAGE / "data" / "visitors.npz", **data)
    print(json.dumps({k: out[k] for k in ("asked", "test", "rule", "weights_in_model")}))
    save_parity(sets, weights[0])


def save_parity(sets, weights):
    """What JAX itself gives for 200 visitors, for the test of the NumPy copy."""
    from looktrain import model

    histories = [v["views"] for v in sets["find"][:200]]
    out = np.concatenate([np.asarray(model.forward(weights, *net.tokens([h]))) for h in histories])
    np.savez_compressed(TESTS / "parity.npz", out=out)


if __name__ == "__main__":
    {"choose": choose, "test": test}[sys.argv[1]]()
