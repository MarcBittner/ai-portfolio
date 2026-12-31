"""The 60 past claims, decided by the same rule with nobody answering."""

import json
from functools import lru_cache
from pathlib import Path

from .rules import decide

PATH = Path(__file__).parent / "data" / "past_claims.json"


@lru_cache(maxsize=1)
def claims():
    return json.loads(PATH.read_text())


def run(limit, use_sheet=True):
    counts = {"right": 0, "wrong": 0, "person": 0}
    wrong = {}
    for c in claims():
        d = decide(c["invoice"], c["order"], c["paid_cents"], c["arrivals"] if use_sheet else None, limit, {})
        if d.verdict == "person":
            counts["person"] += 1
        elif (d.verdict, d.cents) == (c["right"]["verdict"], c["right"]["cents"]):
            counts["right"] += 1
        else:
            counts["wrong"] += 1
            wrong[c["kind"]] = wrong.get(c["kind"], 0) + 1
    return {**counts, "total": len(claims()), "wrong_kinds": [{"kind": k, "count": n} for k, n in wrong.items()]}
