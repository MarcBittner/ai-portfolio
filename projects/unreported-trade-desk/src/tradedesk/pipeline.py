"""Load the source files into SQLite, link records that are the same business, and raise risk signals."""

import csv
import io
import re
import sqlite3
from difflib import SequenceMatcher

from .data import SOURCES, YEAR

SUFFIXES = {"llc", "inc", "co", "company", "the", "online"}
STREET = {"street": "st", "avenue": "ave", "road": "rd", "drive": "dr", "lane": "ln", "court": "ct"}
ID_COLUMN = {"registry": "taxpayer_id", "license": "license_id", "marketplace": "listing_id", "delivery": "merchant_id"}
NAME_COLUMN = {"registry": "business_name", "license": "business_name", "marketplace": "shop_name",
               "delivery": "merchant_name"}
MAX_EXTRA_ROWS = 20
DEFAULT_RULES = {"auto_link": 70, "review": 40, "min_unregistered": 25000, "gap_ratio": 1.5}

SCHEMA = """
CREATE TABLE record(id TEXT PRIMARY KEY, source TEXT, name TEXT, person TEXT, address TEXT, phone TEXT,
  name_key TEXT, person_key TEXT, address_key TEXT, phone_key TEXT, domain TEXT,
  orders INTEGER, avg_price REAL, reported REAL, line INTEGER);
CREATE TABLE link(entity INTEGER, record TEXT);
"""

# Blocking: only pairs that share something are scored.
CANDIDATE_SQL = """
SELECT a.id, b.id FROM record a JOIN record b ON a.id < b.id
WHERE (a.phone_key <> '' AND a.phone_key = b.phone_key)
   OR (a.domain <> '' AND a.domain = b.domain)
   OR (a.address_key <> '' AND a.address_key = b.address_key)
   OR (a.name_key <> '' AND substr(a.name_key, 1, 6) = substr(b.name_key, 1, 6))
ORDER BY a.id, b.id
"""

ENTITY_SQL = """
SELECT l.entity,
  SUM(r.source = 'registry') AS registrations,
  SUM(r.reported) AS reported,
  SUM(r.orders * r.avg_price) AS observed,
  SUM(r.source IN ('marketplace', 'delivery')) AS selling_accounts
FROM link l JOIN record r ON r.id = l.record
GROUP BY l.entity
"""


def words(text):
    return re.findall(r"[a-z0-9]+", text.lower())


def name_key(text):
    spaced = re.sub(r"([a-z])([A-Z])", r"\1 \2", text)
    return "".join(w for w in words(spaced) if w not in SUFFIXES)


def address_key(text):
    return " ".join(STREET.get(w, w) for w in words(text))


def phone_key(text):
    digits = re.sub(r"\D", "", text)
    return digits[-10:] if len(digits) >= 10 else ""


def person_key(text):
    parts = words(text)
    return f"{parts[0][0]} {parts[-1][0]}" if len(parts) > 1 else ""


def read_source(source, text):
    """Returns (rows, rejected). A row that cannot support a finding is rejected with its reason, never guessed."""
    rows, rejected = [], []
    for line, raw in enumerate(csv.DictReader(io.StringIO(text)), start=2):
        row = {k: (v or "").strip() for k, v in raw.items() if k}
        ident, name = row.get(ID_COLUMN[source], ""), row.get(NAME_COLUMN[source], "")
        orders = price = reported = None
        problem = "" if ident and name else "no id or no name"
        if not problem and source in ("marketplace", "delivery"):
            try:
                orders, price = int(row.get("orders", "")), float(row.get("avg_price", ""))
            except ValueError:
                problem = "order count or price is not a number"
            else:
                if not (0 <= orders <= 10_000_000 and 0 <= price <= 1_000_000):
                    problem = "order count or price is out of range"
        if not problem and source == "registry":
            try:
                reported = float(row.get("reported_sales", ""))
            except ValueError:
                problem = "reported sales is not a number"
        if problem:
            rejected.append({"source": source, "line": line, "id": ident, "reason": problem})
            continue
        person = row.get("owner") or row.get("holder") or row.get("contact") or ""
        address, phone = row.get("address", ""), row.get("phone", "")
        rows.append({
            "id": ident, "source": source, "name": name, "person": person, "address": address, "phone": phone,
            "name_key": name_key(name), "person_key": person_key(person), "address_key": address_key(address),
            "phone_key": phone_key(phone), "domain": row.get("website", "").lower(),
            "orders": orders, "avg_price": price, "reported": reported, "line": line,
        })
    return rows, rejected


def score_pair(a, b):
    reasons = []

    def same(key, points, label):
        if a[key] and a[key] == b[key]:
            reasons.append({"why": label, "points": points})

    same("phone_key", 50, "same phone")
    same("domain", 50, "same website")
    same("address_key", 30, "same street address")
    same("person_key", 15, "same initials of the person")
    if a["name_key"] and b["name_key"]:
        ratio = SequenceMatcher(None, a["name_key"], b["name_key"]).ratio()
        if ratio >= 0.55:
            reasons.append({"why": f"names {round(ratio * 100)}% alike", "points": round(ratio * 40)})
    return sum(r["points"] for r in reasons), reasons


def load(extra_csv=""):
    rows, rejected, seen = [], [], set()
    for source, (_, text) in SOURCES.items():
        added = 0
        if source == "marketplace" and extra_csv.strip():
            extra = [line for line in extra_csv.strip().splitlines() if not line.startswith("listing_id,")]
            added = len(extra[:MAX_EXTRA_ROWS])
            text = text + "\n".join(extra[:MAX_EXTRA_ROWS]) + "\n"
        got, bad = read_source(source, text)
        for row in got:
            if row["id"] in seen:
                bad.append({"source": source, "line": row["line"], "id": row["id"], "reason": "id already used"})
                continue
            seen.add(row["id"])
            rows.append(row)
        rejected += bad
        if added:
            for item in bad:
                item["added_by_you"] = item["line"] > len(SOURCES[source][1].splitlines())
    return rows, rejected


def database(rows):
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA)
    if rows:
        columns = list(rows[0])
        db.executemany(
            f"INSERT INTO record({','.join(columns)}) VALUES ({','.join(':' + c for c in columns)})", rows)
    return db


def resolve(db, rules, decisions):
    """Union-find over accepted pairs. A person's 'no' keeps two records apart even through a third record."""
    records = {r["id"]: dict(r) for r in db.execute("SELECT * FROM record ORDER BY rowid")}
    parent = {i: i for i in records}

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    pairs = []
    for left, right in db.execute(CANDIDATE_SQL).fetchall():
        score, reasons = score_pair(records[left], records[right])
        decision = decisions.get(f"{left}|{right}")
        if score < rules["review"] and decision != "same":
            continue
        if decision == "same":
            status = "linked by you"
        elif decision == "different":
            status = "kept apart by you"
        else:
            status = "linked by rule" if score >= rules["auto_link"] else "needs a person"
        pairs.append({"key": f"{left}|{right}", "left": records[left], "right": records[right],
                      "score": score, "reasons": reasons, "status": status})
    apart = [(p["left"]["id"], p["right"]["id"]) for p in pairs if p["status"] == "kept apart by you"]
    order = {"linked by you": 0, "linked by rule": 1}
    for pair in sorted((p for p in pairs if p["status"] in order), key=lambda p: (order[p["status"]], -p["score"])):
        x, y = find(pair["left"]["id"]), find(pair["right"]["id"])
        if x == y:
            continue
        if any({find(m), find(n)} == {x, y} for m, n in apart):
            pair["status"] = "not joined: you kept these businesses apart"
            continue
        parent[y] = x
    numbers = {}
    for i in records:
        numbers.setdefault(find(i), len(numbers) + 1)
    db.executemany("INSERT INTO link VALUES (?, ?)", [(numbers[find(i)], i) for i in records])
    return pairs


def money(value):
    return f"${value:,.0f}"


def cases(db, rules, pairs):
    out = []
    for e in db.execute(ENTITY_SQL).fetchall():
        members = [dict(r) for r in db.execute(
            "SELECT r.* FROM link l JOIN record r ON r.id = l.record WHERE l.entity = ? ORDER BY r.rowid",
            (e["entity"],))]
        ids = {m["id"] for m in members}
        observed, reported = e["observed"] or 0, e["reported"] or 0
        selling = [m for m in members if m["orders"] is not None]
        waiting = [p for p in pairs if p["status"] == "needs a person"
                   and (p["left"]["id"] in ids) != (p["right"]["id"] in ids)]
        signals = []
        if not e["registrations"] and observed >= rules["min_unregistered"]:
            signals.append({"signal": "Sells, and no tax registration was matched", "points": 50,
                            "cites": [m["id"] for m in selling]})
        if e["registrations"] and observed > reported * rules["gap_ratio"] and observed - reported >= 25000:
            signals.append({"signal": f"Seen sales {money(observed)} against {money(reported)} reported",
                            "points": 40, "cites": sorted(ids)})
        if signals and e["selling_accounts"] > 1:
            signals.append({"signal": f"Sells through {e['selling_accounts']} accounts", "points": 10,
                            "cites": [m["id"] for m in selling]})
        if not signals:
            continue
        gap = max(observed - reported, 0)
        score = sum(s["points"] for s in signals) + min(int(gap // 10000), 30)
        orders = sum(m["orders"] for m in selling)
        supports = [f"The platform files show {orders:,} orders in {YEAR}; "
                    + f"orders times average price is {money(observed)}."]
        limits = ["An average price times an order count is an estimate. It includes any refunds and cancellations.",
                  "It is a reason to ask for books and bank records, not proof that tax is owed."]
        if not e["registrations"]:
            limits.append("'Not registered' means no registry row was matched. "
                          + "A registration under another name or county would not show here.")
        if waiting:
            limits.append(f"{len(waiting)} possible match{'es' if len(waiting) > 1 else ''} still wait"
                          f"{'' if len(waiting) > 1 else 's'} for a person; the figures can change.")
        out.append({
            "entity": e["entity"],
            "name": next((m["name"] for m in members if m["source"] == "registry"), members[0]["name"]),
            "score": score, "observed": observed, "reported": reported if e["registrations"] else None,
            "gap": gap, "registered": bool(e["registrations"]), "signals": signals, "supports": supports,
            "limits": limits, "waiting": [p["key"] for p in waiting], "records": members,
        })
    return sorted(out, key=lambda c: (-c["score"], c["name"]))


def run(decisions=None, rules=None, extra_csv=""):
    rules = {**DEFAULT_RULES, **(rules or {})}
    rows, rejected = load(extra_csv)
    db = database(rows)
    try:
        pairs = resolve(db, rules, decisions or {})
        found = cases(db, rules, pairs)
        entities = db.execute("SELECT COUNT(DISTINCT entity) FROM link").fetchone()[0]
    finally:
        db.close()
    loaded = [{"source": s, "label": label, "loaded": sum(r["source"] == s for r in rows),
               "rejected": sum(r["source"] == s for r in rejected)} for s, (label, _) in SOURCES.items()]
    pairs.sort(key=lambda p: (p["status"] != "needs a person", -p["score"], p["key"]))
    return {"year": YEAR, "rules": rules, "sources": loaded, "rejected": rejected, "records": len(rows),
            "entities": entities, "pairs": pairs, "cases": found,
            "sql": {"candidate pairs": CANDIDATE_SQL.strip(), "figures per business": ENTITY_SQL.strip()}}
