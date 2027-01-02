"""The release check. It reads the labels shoppers' searches were given, and nothing else."""

from .engine import TODAY, read
from .judge import LIMIT, judge, overall


def labels():
    return read("labels.json")


def run(shop, config, marked=None):
    marked = labels() if marked is None else marked
    rows = []
    for s in shop.searches:
        old = shop.rank(s["query"], TODAY)["both"]
        new = shop.rank(s["query"], config)["both"]
        rows.append({"id": s["id"], "query": s["query"],
                     **judge(old, new, marked.get(s["id"], {}))})
    n = len(rows)
    return {
        "result": overall(rows),
        "rows": rows,
        "before": [sum(r["old"][i] for r in rows) / n for i in (0, 1)],
        "after": [sum(r["new"][i] for r in rows) / n for i in (0, 1)],
        "change": [sum(r[k] for r in rows) / n for k in ("low", "high")],
        "worse": sum(r["verdict"] == "worse" for r in rows),
        "better": sum(r["low"] > LIMIT for r in rows),
        "unknown": sum(r["verdict"] == "unknown" for r in rows),
    }


def worst(rows):
    worse = [r for r in rows if r["verdict"] == "worse"]
    if worse:
        return min(worse, key=lambda r: (r["high"], r["low"], r["id"]))
    open_ = [r for r in rows if r["verdict"] == "unknown"]
    return min(open_ or rows, key=lambda r: (r["low"], r["id"]))
