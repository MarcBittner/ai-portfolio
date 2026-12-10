"""Scores two reader versions on the labelled cases. Exits 1 if the current one files a wrong value."""

from __future__ import annotations

import sys

from benefits import extract
from benefits.data import CASES

VERSIONS = {"v1 first match": extract.read_v1, "v2 evidence scored": extract.read_v2}
CURRENT = "v2 evidence scored"


def score(read) -> dict:
    wrong_confident = right_route = filed = filed_wrong = 0
    rows = []
    for c in CASES:
        fields = read(c)
        d = extract.decide(fields, c)
        bad = [f["label"] for f in fields
               if f["confidence"] >= extract.THRESHOLD and f["value"] != c["truth"][f["name"]]]
        wrong_confident += len(bad)
        right_route += d["route"] == c["expect"]
        filed += d["route"] == "file"
        filed_wrong += d["route"] == "file" and bool(bad or c["expect"] == "person")
        rows.append({"case": c["id"], "want": c["expect"], "got": d["route"], "wrong": bad})
    return {"cases": len(CASES), "right_route": right_route, "wrong_confident_fields": wrong_confident,
            "filed": filed, "filed_that_should_not_be": filed_wrong, "rows": rows}


def run() -> dict:
    versions = {name: score(fn) for name, fn in VERSIONS.items()}
    cur = versions[CURRENT]
    gate = cur["filed_that_should_not_be"] == 0 and cur["wrong_confident_fields"] == 0 and cur["right_route"] == cur["cases"]
    return {"versions": versions, "current": CURRENT, "gate": gate}


if __name__ == "__main__":
    res = run()
    for name, s in res["versions"].items():
        print(f"{name:20} route {s['right_route']}/{s['cases']}  wrong-but-confident fields {s['wrong_confident_fields']}  "
              f"filed that should not be {s['filed_that_should_not_be']}")
    print("gate=" + ("pass" if res["gate"] else "FAIL"))
    sys.exit(0 if res["gate"] else 1)
