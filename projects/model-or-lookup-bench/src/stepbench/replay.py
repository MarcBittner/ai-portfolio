"""Replays past orders through the plain route and the recorded model answers, against what the desk entered."""
import json
from collections import defaultdict
from functools import lru_cache

from . import model, readers
from .client import ORDERS, RECORDED, STEPS
from .plan import Counts, Route


def canonical(rules: list[dict]) -> list[dict]:
    """One rule per customer and code: the later one wins. Order does not matter for comparing two sets."""
    kept = {(r["kind"], r["customer"] or "", r.get("written") or ""): r for r in rules}
    return [kept[k] for k in sorted(kept)]


def grade(value, desk) -> str:
    return "handed" if value is None else "right" if value == desk else "wrong"


def replay(rules: list[dict]) -> dict[str, dict]:
    return _replay(json.dumps(canonical(rules), sort_keys=True))


@lru_cache(maxsize=32)
def _replay(key: str) -> dict[str, dict]:
    """order id -> step -> {rule, rule_why, rule_grade, model, model_why, model_grade}"""
    rules, out = json.loads(key), {}
    for o in ORDERS:
        desk = o["desk"]
        plain = readers.read(o, rules, desk)
        ai = model.check(RECORDED.get(o["id"]), o, desk["item"])
        if ai["item"][0]:
            ai["item"] = readers.apply_item_rules(ai["item"][0], readers.written_codes(o), desk["customer"], rules,
                                                  ai["item"][1])
        out[o["id"]] = {s: {"rule": plain[s][0], "rule_why": plain[s][1], "rule_grade": grade(plain[s][0], desk[s]),
                            "model": ai[s][0], "model_why": ai[s][1], "model_grade": grade(ai[s][0], desk[s])}
                        for s in STEPS}
    return out


def months(rules: list[dict], opened: list[dict]) -> tuple[list[int], list[int]]:
    """(months that prove something, months seen). A month proves the rules only if they were fixed before it was
    opened; October was used to write the first rules and never proves anything."""
    now = canonical(rules)
    proof = [o["month"] for o in opened if canonical(o["rules"]) == now]
    return proof, [0] + [o["month"] for o in opened]


def counts(step: str, rules: list[dict], in_months: list[int]) -> Counts:
    run = replay(rules)
    rows = [run[o["id"]][step] for o in ORDERS if o["batch"] in in_months]

    def route(grades):
        return Route(sum(g != "handed" for g in grades), sum(g == "wrong" for g in grades))

    return Counts(len(rows), route([r["rule_grade"] for r in rows]),
                  route([r["model_grade"] for r in rows if r["rule_grade"] == "handed"]),
                  route([r["model_grade"] for r in rows]))


def repeated(rules: list[dict], in_months: list[int]) -> list[dict]:
    """Mistakes of the plain route that come back: same customer, same words, same correction, two orders or more."""
    run, found = replay(rules), defaultdict(list)
    for o in ORDERS:
        if o["batch"] not in in_months:
            continue
        desk, got = o["desk"], run[o["id"]]
        if got["item"]["rule_grade"] == "wrong":
            written = readers.written_codes(o)
            for w, d in {(w, d) for w, d in zip(written, desk["item"]) if w and w != d}:
                found["item", desk["customer"], w, d].append(o["id"])
        if got["date"]["rule_grade"] == "wrong":
            swapped = readers.delivery(o, None, [{"kind": "date", "customer": None, "enter": "month_first"}])[0]
            if swapped == desk["date"]:
                found["date", desk["customer"], "", "month_first"].append(o["id"])
    return sorted(({"kind": k, "customer": c, "written": w, "enter": e, "orders": ids,
                    "model_too": sum(run[i][k]["model_grade"] == "wrong" for i in ids)}
                   for (k, c, w, e), ids in found.items() if len(ids) > 1), key=lambda p: -len(p["orders"]))


def compare(rules: list[dict], with_rules: list[dict], step: str, in_months: list[int]) -> dict[str, list[str]]:
    """What a change of rules does to the plain route, order by order."""
    before, after = replay(rules), replay(with_rules)
    out = {"fixed": [], "stopped": [], "broken": [], "asked": []}
    for o in ORDERS:
        if o["batch"] not in in_months:
            continue
        a, b = before[o["id"]][step]["rule_grade"], after[o["id"]][step]["rule_grade"]
        if a != b:
            out["fixed" if b == "right" else "broken" if b == "wrong" else "stopped" if a == "wrong" else "asked"
                ].append(o["id"])
    return out


def entered_wrong(rules: list[dict], in_months: list[int], modes: dict[str, dict]) -> int:
    """Orders with a wrong answer that no clerk would have looked at. modes: step -> who answers alone."""
    run, n = replay(rules), 0
    for o in ORDERS:
        if o["batch"] not in in_months:
            continue
        for step, way in modes.items():
            r = run[o["id"]][step]
            uses_rule = way["shape"] in ("rule", "rule+model") and r["rule_grade"] != "handed"
            who = "rule" if uses_rule else "model" if way["shape"] in ("model", "rule+model") else None
            if who and way[f"{who}_mode"] == "alone" and r[f"{who}_grade"] == "wrong":
                n += 1
                break
    return n
