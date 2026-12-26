"""Tries each way of reading the file and keeps those that reproduce the client's own totals."""
import sqlite3
from itertools import product

from . import ledger, parse, reading

PREFER = {"rows": "settled", "repeats": "keep", "unit": "iso", "sign": "type", "fee": "subtract"}


def options(table: dict, r: dict) -> list[dict]:
    has = r["columns"]
    return [dict(zip(("decimal", "date_order", "unit", "sign", "fee", "rows", "repeats"), v, strict=True)) for v in product(
        reading.marks(table, has), reading.orders(table, has), reading.CHOICES["unit"],
        reading.CHOICES["sign"] if "type" in has else ("written",),
        reading.CHOICES["fee"] if "fee" in has else ("ignore",),
        reading.CHOICES["rows"] if "status" in has else ("all",),
        reading.CHOICES["repeats"] if "reference" in has else ("keep",))]


def _distance(rows: list[dict], advice: dict, known: dict) -> tuple[int, int, bool]:
    """How many totals close, out of how many, and whether each earlier row agrees with the ledger."""
    sums = dict.fromkeys(advice, 0)
    fresh, clash = set(), False
    for x in rows:
        if x["left_out"]:
            continue
        key = (x["day"], x["currency"])
        sums[key] = sums.get(key, 0) + x["net"]
        old = known.get(x["id"])
        if old is None:
            fresh.add(key)
        elif old != (*key, x["net"]):
            clash = True
    keys = [k for k in sums if k in advice or k in fresh]
    return sum(advice.get(k) == sums[k] for k in keys), len(keys), clash


def search(loads: list[dict], file: dict, r: dict, db: sqlite3.Connection | None = None) -> dict:
    table, advice = parse.table(file["text"]), parse.advice(file["advice"])
    lacking = [reading.FIELDS[f] for f in reading.REQUIRED if f not in r["columns"]]
    if lacking:
        raise ValueError(f"Choose the column for: {', '.join(lacking)}.")
    unknown = reading.unexplained(r)
    if unknown:
        raise ValueError(f"Say first what these words mean: {', '.join(unknown[:5])}.")
    db = db or ledger.replay(loads)
    known = {x["id"]: (x["day"], x["currency"], x["net_minor"]) for x in db.execute("SELECT * FROM ledger")}
    kinds: dict[tuple, dict] = {}
    closest, tries = None, options(table, r)
    for o in tries:
        candidate = {**r, **o, "confirmed": False}
        rows, problems = reading.apply(table, candidate, stop_early=True)
        if problems:
            continue
        closed, of, clash = _distance(rows, advice, known)
        if closest is None or closed > closest["closed"]:
            closest = {"closed": closed, "of": of, "reading": candidate, "says": reading.describe(candidate)}
        if clash or closed < of or not of:
            continue
        moves = tuple((x["line"], x["day"], x["currency"], x["net"]) for x in rows if not x["left_out"])
        score = sum(candidate[k] == v for k, v in PREFER.items())
        if moves not in kinds or score > kinds[moves]["score"]:
            kinds[moves] = {"reading": candidate, "says": reading.describe(candidate), "score": score, "rows": rows}
    found = sorted(kinds.values(), key=lambda k: -k["score"])[:4]
    out = {"tried": len(tries), "found": [{"reading": f["reading"], "says": f["says"]} for f in found], "closest": closest,
           "differ": [], "question": ""}
    if len(found) > 1:
        sides = [{x["line"]: x for x in f["rows"]} for f in found]
        for n in sorted(sides[0]):
            counted = [s[n]["net"] if not s[n]["left_out"] else None for s in sides]
            if len(set(counted)) > 1:
                x = sides[0][n]
                out["differ"].append({"line": n, "id": x["id"], "reference": x["reference"], "day": x["day"], "type": x["type"],
                                      "status": x["status"], "currency": x["currency"],
                                      "counts": [parse.show(c, x["currency"]) for c in counted],
                                      "why": [s[n]["left_out"] for s in sides]})
        out["differ"] = out["differ"][:20]
        out["question"] = question(out["differ"], [f["reading"] for f in found])
    return out


def question(differ: list[dict], readings: list[dict]) -> str:
    lines = [f"{'Two' if len(readings) == 2 else 'Several'} ways of reading your file both give exactly the payout totals you sent. "
             "They differ in these rows:", ""]
    for d in differ:
        amount = next(c for c in d["counts"] if c is not None)
        lines.append(f"- Transaction {d['id']}, order {d['reference'] or 'none'}, {d['day']}, {amount} {d['currency']}, "
                     f"status {d['status'] or 'none'}")
    lines += ["", "Which of these rows did you pay out? Please confirm one:"]
    for letter, r in zip("ABCD", readings, strict=False):
        parts = [reading.WORDS[k][r[k]] for k in ("unit", "sign", "fee", "rows", "repeats", "date_order") if len({x[k] for x in readings}) > 1]
        lines.append(f"{letter}. {'; '.join(parts)}.")
    return "\n".join(lines)
