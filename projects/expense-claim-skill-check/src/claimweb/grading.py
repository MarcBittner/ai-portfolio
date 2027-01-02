"""Compares decisions with the right answers, line by line. The two kinds of mistake are never added."""

import json
from functools import cache

from . import recordings
from .instructions import ROOT, WAYS


@cache
def right():
    return {case["id"]: case["lines"] for case in json.loads((ROOT / "evals" / "evals.json").read_text())["evals"]}


def score(cid, lines):
    if lines is None:
        return None
    got = {d["line"]: d["amount_usd"] for d in lines}
    wanted = [row[0] for row in right()[cid]]
    return {"wrong_paid": sum(got.get(i, 0) > amount + 0.005 for i, amount in enumerate(wanted, 1)),
            "good_stopped": sum(got.get(i, 0) < amount - 0.005 for i, amount in enumerate(wanted, 1))}


@cache
def summary(way):
    """The first run of each claim, counted."""
    total = {"claims": 0, "wrong_paid": 0, "good_stopped": 0, "words": 0}
    words = []
    for cid in right():
        run = recordings.first(way, cid)
        s = score(cid, recordings.decision(run))
        if s is None:
            continue
        total["claims"] += 1
        total["wrong_paid"] += s["wrong_paid"]
        total["good_stopped"] += s["good_stopped"]
        words.append(run["words_read"])
    total["words"] = round(sum(words) / len(words)) if words else 0
    return total


def report():
    """Every wrong line of every run, for the read-me."""
    out = []
    for way in WAYS:
        for cid in right():
            for run in recordings.all_runs(way, cid):
                lines = recordings.decision(run)
                if lines is None:
                    out.append((way, cid, run["n"], "broke off"))
                    continue
                for d in sorted(lines, key=lambda d: d["line"]):
                    amount = right()[cid][d["line"] - 1][0]
                    if abs(d["amount_usd"] - amount) > 0.005:
                        out.append((way, cid, run["n"], f"line {d['line']}: paid {d['amount_usd']}, right {amount}"))
    return out
