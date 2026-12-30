"""Serves the page and runs the planning SQL of a release over made-up customer models in SQLite."""

import json
import os
import sqlite3
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

WEB = Path(__file__).resolve().parent / "dist"
MONTHS = ["2026-07", "2026-08", "2026-09"]
MICRO = 1_000_000
RATES = {"USD": (1.0, 1.0), "GBP": (1.27, 1.31), "MXN": (0.055, 0.052), "EUR": (1.09, 1.12), "CAD": (0.73, 0.71)}
CUSTOMERS = {
    "foods": [("US", "USD", 41), ("UK", "GBP", 17), ("MX", "MXN", 23)],
    "parts": [("US", "USD", 30), ("DE", "EUR", 19), ("AT", "EUR", 8)],
    "drinks": [("US", "USD", 26), ("WEST", "USD", 12), ("CA", "CAD", 9)],
}
ACCOUNTS = {"4000": "revenue", "5000": "cogs", "1000": "cash", "1200": "inventory", "6900": "pool"}


def build() -> dict[str, list[dict]]:
    t: dict[str, list[dict]] = {k: [] for k in ("entity", "mapping", "fx", "gl", "volume", "price")}
    for i, m in enumerate(MONTHS):
        for cur, (avg, close) in RATES.items():
            drift = 1 if cur == "USD" else 1 + i * 0.006
            t["fx"].append({"currency": cur, "month": m, "avg": round(avg * drift * MICRO), "close": round(close * drift * MICRO)})
    for c, (name, entities) in enumerate(CUSTOMERS.items()):
        for account, line in ACCOUNTS.items():
            t["mapping"].append({"customer": name, "account": account, "line": line, "current": 1})
        for e, (ent, cur, heads) in enumerate(entities):
            t["entity"].append({"customer": name, "id": ent, "currency": cur, "headcount": heads})
            for i, m in enumerate(MONTHS):
                for a, account in enumerate(ACCOUNTS):
                    cents = 1_000_003 + 7_919_117 * (c + 1) + 1_300_021 * (e + 1) * (a + 2) + 410_009 * i
                    t["gl"].append({"customer": name, "entity": ent, "account": account, "month": m, "cents": cents, "partner": None})
                for p, product in enumerate(("case-12", "case-24")):
                    t["volume"].append({"customer": name, "entity": ent, "product": product, "month": m, "units": 900 + 137 * e + 61 * i + 40 * p})
        for i, m in enumerate(MONTHS):
            t["gl"].append({"customer": name, "entity": entities[1][0], "account": "4000", "month": m, "cents": 2_500_000 + i * 1111, "partner": entities[0][0]})
            for p, product in enumerate(("case-12", "case-24")):
                if not (name == "drinks" and m == "2026-09" and p == 1):
                    t["price"].append({"customer": name, "product": product, "month": m, "cents": 1875 + 640 * p + 25 * i + 90 * c})
    t["mapping"].append({"customer": "parts", "account": "4000", "line": "revenue", "current": 0})
    return t


DATA = build()
COLUMNS = {
    "entity": "customer, id, currency, headcount",
    "mapping": "customer, account, line, current",
    "fx": "currency, month, avg, close",
    "gl": "customer, entity, account, month, cents, partner",
    "volume": "customer, entity, product, month, units",
    "price": "customer, product, month, cents",
}

REVENUE = """SELECT m.line, SUM((g.cents * f.avg + 500000) / 1000000)
FROM gl g
JOIN mapping m ON m.customer = g.customer AND m.account = g.account{current}
JOIN entity e ON e.customer = g.customer AND e.id = g.entity
JOIN fx f ON f.currency = e.currency AND f.month = g.month
WHERE g.customer = :customer AND g.month = :month AND m.line IN ('revenue', 'cogs')
  AND {eliminate}
GROUP BY m.line"""

BALANCE = """SELECT m.line, SUM((g.cents * f.{rate} + 500000) / 1000000)
FROM gl g
JOIN mapping m ON m.customer = g.customer AND m.account = g.account AND m.current = 1
JOIN entity e ON e.customer = g.customer AND e.id = g.entity
JOIN fx f ON f.currency = e.currency AND f.month = g.month
WHERE g.customer = :customer AND g.month = :month AND m.line IN ('cash', 'inventory')
GROUP BY m.line"""

POOL = """WITH pool AS (
  SELECT SUM((g.cents * f.avg + 500000) / 1000000) AS p
  FROM gl g
  JOIN entity e ON e.customer = g.customer AND e.id = g.entity
  JOIN fx f ON f.currency = e.currency AND f.month = g.month
  WHERE g.customer = :customer AND g.month = :month AND g.account = '6900'
), heads AS (
  SELECT SUM(headcount) AS h FROM entity WHERE customer = :customer
)"""

ALLOCATE_EXACT = POOL + """, share AS (
  SELECT e.id, pool.p, pool.p * e.headcount / heads.h AS base, pool.p * e.headcount % heads.h AS rest
  FROM entity e, pool, heads WHERE e.customer = :customer
)
SELECT id, base + (ROW_NUMBER() OVER (ORDER BY rest DESC, id) <= p - SUM(base) OVER ()) FROM share"""

ALLOCATE_ROUNDED = POOL + """
SELECT e.id, (pool.p * e.headcount * 2 + heads.h) / (2 * heads.h)
FROM entity e, pool, heads WHERE e.customer = :customer"""

PLAN = """SELECT v.entity, SUM((v.units * p.cents * f.avg + 500000) / 1000000)
FROM volume v
JOIN price p ON p.customer = v.customer AND p.product = v.product AND p.month = {price_month}
JOIN entity e ON e.customer = v.customer AND e.id = v.entity
JOIN fx f ON f.currency = e.currency AND f.month = v.month
WHERE v.customer = :customer AND v.month = :month
GROUP BY v.entity"""

CARRY = """(SELECT MAX(month) FROM price
  WHERE customer = v.customer AND product = v.product AND month <= v.month)"""

CHANGES = ("mapping", "elimination", "rate", "rounding", "price")
RULES = ("revenue", "balance", "allocation", "plan")


def sql_for(rule: str, changes: set[str]) -> str:
    if rule == "revenue":
        keep = "g.partner IS NULL"
        if "elimination" in changes:
            keep = "(g.partner IS NULL OR e.currency <> (SELECT currency FROM entity x\n       WHERE x.customer = g.customer AND x.id = g.partner))"
        return REVENUE.format(current="" if "mapping" in changes else " AND m.current = 1", eliminate=keep)
    if rule == "balance":
        return BALANCE.format(rate="avg" if "rate" in changes else "close")
    if rule == "allocation":
        return ALLOCATE_ROUNDED if "rounding" in changes else ALLOCATE_EXACT
    return PLAN.format(price_month="v.month" if "price" in changes else CARRY)


def database() -> sqlite3.Connection:
    db = sqlite3.connect(":memory:")
    for table, columns in COLUMNS.items():
        names = columns.split(", ")
        db.execute(f"CREATE TABLE {table} ({columns})")
        db.executemany(f"INSERT INTO {table} VALUES ({', '.join('?' * len(names))})", [[r[n] for n in names] for r in DATA[table]])
    return db


def run(body: object) -> tuple[int, dict]:
    def bad(field: str, why: str) -> tuple[int, dict]:
        return 400, {"error": f'field "{field}" {why}'}

    if not isinstance(body, dict):
        return bad("body", "must be a JSON object")
    changes, cases = body.get("changes"), body.get("cases")
    if not isinstance(changes, list) or any(c not in CHANGES for c in changes):
        return bad("changes", "must list known changes")
    if not isinstance(cases, list) or not 0 < len(cases) <= 100:
        return bad("cases", "must hold 1 to 100 cases")
    for case in cases:
        if not isinstance(case, dict):
            return bad("cases", "must hold objects")
        for field, known in (("customer", tuple(CUSTOMERS)), ("rule", RULES), ("month", tuple(MONTHS))):
            if case.get(field) not in known:
                return bad(field, "must be one of: " + ", ".join(known))
    db = database()
    rows = [dict(db.execute(sql_for(c["rule"], set(changes)), {"customer": c["customer"], "month": c["month"]})) for c in cases]
    db.close()
    return 200, {"results": rows, "sql": {r: sql_for(r, set(changes)) for r in RULES}}


class Handler(SimpleHTTPRequestHandler):
    extensions_map = {**SimpleHTTPRequestHandler.extensions_map, ".js": "text/javascript"}

    def reply(self, status: int, data: object) -> None:
        raw = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def end_headers(self) -> None:
        self.send_header("cache-control", "private, no-store")
        self.send_header("x-content-type-options", "nosniff")
        super().end_headers()

    def list_directory(self, path):  # noqa: ARG002
        self.send_error(404)

    def do_GET(self) -> None:
        if self.path == "/health":
            self.reply(200, {"ok": True})
        elif self.path == "/api/data":
            self.reply(200, DATA)
        else:
            super().do_GET()

    def do_POST(self) -> None:
        if self.path != "/api/run":
            self.reply(404, {"error": "not found"})
            return
        try:
            size = int(self.headers.get("content-length") or 0)
            if not 0 < size <= 20_000:
                raise ValueError
            body = json.loads(self.rfile.read(size))
        except (ValueError, RecursionError):
            self.reply(400, {"error": 'field "body" must be JSON of at most 20000 bytes'})
            return
        self.reply(*run(body))


def serve(port: int) -> ThreadingHTTPServer:
    return ThreadingHTTPServer(("0.0.0.0", port), lambda *a: Handler(*a, directory=str(WEB)))


if __name__ == "__main__":
    serve(int(os.environ.get("PORT", "8080"))).serve_forever()
