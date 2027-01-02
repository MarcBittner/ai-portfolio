"""One question about one building: fetch the records nearby, settle each, say what the three sources say."""

import sqlite3
import time
from functools import cache

from .address import parse
from .gateway import MODELS, Gateway
from .match import KINDS, difference, settle, streets
from .pairs import SOURCE_NAMES, pair_id, pair_text, second_town
from .proof import proven
from .town import Building, Record

BARS = (2, 5, 10)
CHECKED, ASKED = second_town()
GATEWAY = Gateway(CHECKED)


def _prepared() -> list:
    wanted = ["lettered", "renamed_street", "ranged", "hyphen", "one_lot_three", "corner", "changed_lot"]
    picked = [ASKED[0]]
    for situation in wanted:
        picked.append(next(q for q in ASKED if q.situation == situation))
    return picked


BY_ADDRESS = {q.address: q for q in _prepared()}
PREPARED = list(BY_ADDRESS)
DEFAULT = PREPARED[0]


def _database() -> tuple:
    db = sqlite3.connect(":memory:", check_same_thread=False)
    db.execute("CREATE TABLE records (number TEXT PRIMARY KEY, street TEXT, lead INTEGER, digits TEXT, parcel TEXT)")
    rows = {r.number: r for q in ASKED for r in q.records}
    for r in rows.values():
        a = parse(r.address)
        db.execute("INSERT INTO records VALUES (?, ?, ?, ?, ?)",
                   (r.number, a.street, a.low, a.number.replace("-", ""), r.parcel))
    db.commit()
    return db, rows


DB, RECORDS = _database()


def retrieve(b: Building) -> list:
    """Every record that is "almost" this address. Generous on purpose: matching comes after."""
    known = streets(b)
    lots = [b.parcel, *b.former_parcels]
    clauses, values = [f"parcel IN ({','.join('?' * len(lots))})"], lots
    for street, number in known.items():
        head = int(number.split("-")[0])
        clauses.append("(street = ? AND (lead BETWEEN ? AND ? OR digits = ?))")
        values += [street, head - 25, head + 25, number.replace("-", "")]
    found = DB.execute(f"SELECT number FROM records WHERE {' OR '.join(clauses)}", values).fetchall()
    order = {"tax": 0, "listing": 1, "cleanup": 2}
    return sorted((RECORDS[n] for (n,) in found), key=lambda r: (order[r.source], r.number))


def decide(b: Building, r: Record, bar: int) -> dict:
    start = time.perf_counter()
    s = settle(b, r)
    out = {"verdict": s.verdict, "who": "code", "kind": s.kind, "pair": pair_id(b, r), "calls": [], "reason": s.reason}
    if s.verdict is None:
        out["verdict"], out["who"], out["calls"] = GATEWAY.route(out["pair"], pair_text(b, r), s.kind, bar)
    out["code_ms"] = round((time.perf_counter() - start) * 1000, 3)
    return out


def _fact(r: Record) -> dict:
    if r.source == "tax":
        text = f"Owner {r.owner.rstrip('.')}. Floor area {r.area:,} sq ft. Parcel (county lot number) {r.parcel}."
    elif r.source == "listing":
        text = f"Floor area as advertised: {r.area:,} sq ft."
    elif r.status == "open":
        text = f"Open case: {r.note}, opened {r.date}."
    else:
        text = f"Closed case: {r.note}, opened {r.date}, closed {r.closed}."
    return {"record": r.number, "source": SOURCE_NAMES[r.source], "date": r.closed or r.date, "text": text,
            "written": r.address}


def sentence(used: list, unsettled: list) -> str:
    """What the register says, from the states of the matched cases and of those left open."""
    parts = []
    if "open" in used:
        parts.append("There is an open cleanup case on this building.")
    if "open" in unsettled:
        parts.append("There is an open case next door or here; the records do not settle it.")
    if "closed" in unsettled:
        parts.append("There is a closed case next door or here; the records do not settle it.")
    if "closed" in used and "open" not in used and "open" not in unsettled:
        parts.append("The case matched to this building is closed.")
    return " ".join(parts) or "No cleanup case found in the register for this building."


def _why(b: Building, r: Record, d: dict, bar: int) -> str:
    if d["who"] == "code":
        return d["reason"]
    how = difference(b, parse(r.address))
    how = how[0].upper() + how[1:]
    if d["verdict"] == "different":
        return f"{how}. {MODELS[d['who']]['label']} read it as another building."
    if d["calls"]:
        return f"{how}. Each model allowed to decide this answered \"cannot tell\"."
    return f"{how}. No model has proven itself on this kind of difference at {bar} in 100."


@cache
def over_all(bar: int) -> dict:
    """The 40 questions at one bar, against the town's right answers."""
    wrong = left = 0
    cents = 0.0
    for q in ASKED:
        for r in q.records:
            d = decide(q.building, r, bar)
            cents += sum(c["cents"] for c in d["calls"])
            left += d["verdict"] is None
            wrong += d["verdict"] == "same" and r.truth != q.building.key
    return {"questions": len(ASKED), "wrong_used": wrong, "left_open": left,
            "cents_per_100": round(cents * 100 / len(ASKED), 2)}


def proof_table(bar: int) -> list:
    rows = []
    for kind, label in KINDS.items():
        row = {"kind": kind, "label": label}
        for size in MODELS:
            entry = GATEWAY.proof[size].get(kind)
            row[size] = {**entry, "proven": proven(entry, bar)} if entry else None
        rows.append(row)
    return rows


def _rows(r: Record, d: dict) -> list:
    base = {"record": r.number, "written": r.address, "pair": d["pair"], "kind": d["kind"] or "none", "code_ms": d["code_ms"]}
    if not d["calls"]:
        return [{**base, "who": d["who"], "model": "", "verdict": d["verdict"] or "left open", "proof": "",
                 "tokens_in": 0, "tokens_out": 0, "cents": 0.0}]
    rows = []
    for n, c in enumerate(d["calls"]):
        p = c["proof"]
        rows.append({**base, "code_ms": d["code_ms"] if n == 0 else 0.0, "who": c["who"], "model": c["model"],
                     "verdict": c["verdict"],
                     "proof": f"{p['wrong']} of {p['decided']} wrong, at most {p['upper']} in 100",
                     "tokens_in": c["tokens_in"], "tokens_out": c["tokens_out"], "cents": c["cents"]})
    return rows


def answer(address: str, bar: int) -> dict:
    if address not in BY_ADDRESS:
        raise ValueError("This demo answers only for its eight prepared addresses.")
    if bar not in BARS:
        raise ValueError("The bar is 2, 5 or 10 wrong matches in 100.")
    q = BY_ADDRESS[address]
    b = q.building
    used = {"tax": [], "listing": [], "cleanup": []}
    unsettled = {"tax": [], "listing": [], "cleanup": []}
    not_used, left_open, rows = [], [], []
    for r in retrieve(b):
        d = decide(b, r, bar)
        rows += _rows(r, d)
        if d["verdict"] == "same":
            used[r.source].append(r)
            continue
        item = {**_fact(r), "reason": _why(b, r, d, bar)}
        if d["verdict"] == "different":
            not_used.append(item)
        else:
            unsettled[r.source].append(r)
            left_open.append(item)

    def block(source: str, none: str, maybe: str) -> dict:
        says = "" if used[source] else (maybe if unsettled[source] else none)
        return {"says": says, "facts": [_fact(r) for r in used[source]]}

    areas = {r.area for s in ("tax", "listing") for r in used[s]}
    return {
        "address": address,
        "question": q.text,
        "bar": bar,
        "tax": block("tax", "No tax record found for this building.",
                     "Not settled: the tax record found may be this building's or a neighbor's."),
        "listing": block("listing", "No listing found for this building.",
                         "Not settled: the listing found may be for this building or a neighbor."),
        "cleanup": {"says": sentence([r.status for r in used["cleanup"]], [r.status for r in unsettled["cleanup"]]),
                    "facts": [_fact(r) for r in used["cleanup"]]},
        "areas_differ": len(areas) > 1,
        "not_used": not_used,
        "open": left_open,
        "totals": over_all(bar),
        "how": {"rows": rows, "cents": sum(r["cents"] for r in rows),
                "tokens_in": sum(r["tokens_in"] for r in rows), "tokens_out": sum(r["tokens_out"] for r in rows)},
        "proof": proof_table(bar),
    }
