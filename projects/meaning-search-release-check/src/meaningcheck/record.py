"""How good is the check: the 40 made-up changes against what is known about each."""

from . import check
from .engine import TODAY, read
from .judge import GAINS, dcg


def average(shop, config, marked):
    """The rule most teams begin with: unlabelled products earn nothing."""
    total = 0.0
    for s in shop.searches:
        labels = marked.get(s["id"], {})
        ideal = dcg(sorted((GAINS[x] for x in labels.values()), reverse=True)[:5])
        shown = shop.rank(s["query"], config)["both"]
        total += dcg([GAINS.get(labels.get(p), 0.0) for p in shown]) / ideal if ideal else 0.0
    return total / len(shop.searches)


def count(rows, answer):
    return {
        "bad": sum(r["bad"] for r in rows),
        "good": sum(not r["bad"] for r in rows),
        "bad_stopped": sum(r["bad"] and r[answer] == "stop" for r in rows),
        "bad_released": sum(r["bad"] and r[answer] == "release" for r in rows),
        "good_stopped": sum(not r["bad"] and r[answer] == "stop" for r in rows),
        "asked": sum(r[answer] == "label" for r in rows),
        "bad_asked": sum(r["bad"] and r[answer] == "label" for r in rows),
    }


def run(shop, changes=None):
    marked = check.labels()
    bad = read("change_truth.json")
    today = average(shop, TODAY, marked)
    rows = []
    for c in read("changes.json") if changes is None else changes:
        checked = check.run(shop, c["config"], marked)
        result = checked["result"]
        rows.append({
            "n": c["n"], "title": c["title"], "aside": c["aside"], "bad": bad[str(c["n"])],
            "check": "stop" if result == "fall" else result,
            "worse_searches": [r["query"] for r in checked["rows"] if r["verdict"] == "worse"],
            "average": "release" if average(shop, c["config"], marked) >= today - 1e-9 else "stop",
        })
    groups = {"design": [r for r in rows if not r["aside"]], "aside": [r for r in rows if r["aside"]]}
    return {
        "rows": rows,
        "counts": {name: {"check": count(g, "check"), "average": count(g, "average")}
                   for name, g in groups.items()},
    }
