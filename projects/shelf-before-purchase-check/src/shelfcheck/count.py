"""How often the rules were right, on the half of the invented products their words were not set on.

Only this file reads the answer key.
"""
import csv
import itertools
from collections import Counter

from . import engine

KINDS = ("patient size", "connector", "case size", "relabeled", "three firms", "other")


def kind_of(x, y, firms_with_product) -> str:
    """Each pair is counted once, under the first of these that fits."""
    for prop, name in (("size", "patient size"), ("connector", "connector")):
        if x["props"].get(prop) != y["props"].get(prop):
            return name
    if x["size"] is None or y["size"] is None:
        return "case size"
    if x["was"] or y["was"]:
        return "relabeled"
    return "three firms" if firms_with_product == 3 else "other"


def count(lists: dict, relabel, key_file=engine.HERE / "data" / "answer_key.csv", half="2") -> dict:
    with open(key_file, newline="") as f:
        key = {(r["firm"], r["part_number"]): (r["product"], r["half"]) for r in csv.DictReader(f)}
    m = engine.model(lists, relabel)
    lines = m["lines"]
    truth = [key[x["firm"], x["part_number"]] for x in lines]
    firms = Counter(product for product, _ in truth)
    joined = {frozenset(p) for members in m["clusters"] for p in itertools.combinations(members, 2)}
    asked = set()
    for q in m["questions"].values():
        if q["type"] == "group":
            asked |= {frozenset(p) for p in itertools.combinations(q["lines"], 2)}
        elif q["type"] != "size":
            asked |= {frozenset(p) for p in q["cross"]}
    half_two = [i for i, (_, on) in enumerate(truth) if on == half]
    same = {frozenset(p) for p in itertools.combinations(half_two, 2) if truth[p[0]][0] == truth[p[1]][0]}
    missed = same - joined - asked
    wrong = {p for p in joined if len({truth[i][0] for i in p}) == 2 and any(truth[i][1] == half for i in p)}

    def by_kind(pairs):
        found = Counter(kind_of(*(lines[i] for i in sorted(p)), max(firms[truth[i][0]] for i in p)) for p in pairs)
        return {k: found[k] for k in KINDS if found[k]}

    return {"products": len({truth[i][0] for i in half_two}), "lines": len(half_two), "same_pairs": len(same),
            "joined": len(same & joined), "asked": len((same & asked) - joined),
            "missed": {"total": len(missed), "kinds": by_kind(missed)},
            "wrong": {"total": len(wrong), "kinds": by_kind(wrong)}}


def to_settle(questions: list, share=0.8) -> dict:
    """Questions needed to settle this share of the money that hangs, biggest first against list order."""
    total = sum(q["money"] for q in questions)

    def needed(order):
        have = 0
        for n, q in enumerate(order, 1):
            have += q["money"]
            if total and have >= share * total:
                return n
        return 0

    return {"by_money": needed(sorted(questions, key=lambda q: -q["money"])),
            "by_list": needed(sorted(questions, key=lambda q: (min(q["at"]), q["key"]))), "total": len(questions)}
