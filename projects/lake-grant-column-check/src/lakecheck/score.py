"""Runs the checker over a set of cases and compares with the answers written by their maker."""

import json
from functools import cache

from lakecheck.__main__ import DATA, load
from lakecheck.review import review


@cache
def score(name):
    cases, key = load(DATA / "cases" / f"{name}.json"), load(DATA / "cases" / f"{name}_answers.json")
    result = {"seed": key["seed"], "faults": 0, "found": 0, "clean": 0, "stopped": 0, "missed": []}
    for case in cases:
        expected = key["answers"][case["id"]]
        answer = review(case["plan"], case["grants"], case["owners"])
        if "clean" in expected:
            result["clean"] += 1
            if answer["state"] != "ready":
                result["stopped"] += 1
                result["missed"].append(f"{case['id']}: clean ({expected['clean']}) was stopped")
            continue
        result["faults"] += 1
        wanted = tuple(expected[k] for k in ("reader", "table", "column", "code"))
        got = [(f["reader"], f["table"], f["column"], f["code"]) for f in answer["findings"]]
        if wanted in got:
            result["found"] += 1
        else:
            result["missed"].append(f"{case['id']}: rule {expected['rule']}, wanted {wanted}, got {got}")
    return result


if __name__ == "__main__":
    import sys

    print(json.dumps(score(sys.argv[1]), indent=1))
