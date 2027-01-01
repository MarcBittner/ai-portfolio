"""Compares a run with the answers written down before the checker was written."""

import csv

from .engine import DATA


def score(result: dict) -> dict:
    with (DATA / "answer_key.csv").open(newline="") as handle:
        key = {(r["client"], r["account"]): r["answer"] for r in csv.DictReader(handle)}
    wrong = {"wrong_stops": 0, "wrong_fine": 0, "wrong_not_known": 0}
    names = []
    for client in result["clients"].values():
        for item in client["accounts"]:
            expected = key.pop((client["key"], item["account"]))
            got = item["verdict"]
            if got == expected:
                continue
            names.append(f"{client['name']}: {item['account']} should be {expected}, is {got}")
            kind = {"stops": "wrong_stops", "not_known": "wrong_not_known"}.get(got, "wrong_fine")
            wrong[kind] += 1
    if key:
        raise ValueError(f"accounts in the key that the run does not have: {sorted(key)}")
    return {"accounts": sum(len(c["accounts"]) for c in result["clients"].values()),
            "wrong": names, **wrong}
