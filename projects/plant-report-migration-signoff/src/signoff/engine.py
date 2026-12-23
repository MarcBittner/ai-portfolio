import sqlite3
import threading
from datetime import datetime
from zoneinfo import ZoneInfo

from . import data
from .rules import CHANGES, LEGACY_SQL, new_sql

# key -> (name, SQL over one month of lines, unit)
REPORTS = {
    "revenue": ("Net shipped revenue", "SUM(pieces * unit_price)", "$"),
    "units": ("Units shipped", "SUM(pieces)", ""),
    "ontime": ("On-time delivery", "100.0 * SUM(on_time) / COUNT(*)", "%"),
}
FIRST_QUEUE = ["uom", "canceled", "interco", "minus5", "promise"]


class Refused(Exception):
    pass


def local_date(utc: str, tz: str) -> str:
    moment = datetime.fromisoformat(utc).replace(tzinfo=ZoneInfo("UTC"))
    return moment.astimezone(ZoneInfo(tz)).date().isoformat()


class Project:
    def __init__(self):
        self.lock = threading.RLock()
        self.db = sqlite3.connect(":memory:", check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.create_function("local_date", 2, local_date, deterministic=True)
        self.db.executescript("""
            CREATE TABLE plants (plant TEXT PRIMARY KEY, tz TEXT);
            CREATE TABLE items (item_id TEXT PRIMARY KEY, name TEXT, units_per_box INTEGER);
            CREATE TABLE customers (customer_id TEXT PRIMARY KEY, name TEXT, intercompany INTEGER);
            CREATE TABLE so_lines (line_id TEXT PRIMARY KEY, plant TEXT, customer_id TEXT, item_id TEXT,
                qty INTEGER, unit TEXT, unit_price REAL, status TEXT, requested_ship TEXT,
                confirmed_ship TEXT, shipped_utc TEXT);
        """)
        self.db.executemany("INSERT INTO plants VALUES (?,?)", data.PLANTS)
        self.db.executemany("INSERT INTO items VALUES (?,?,?)", [i[:3] for i in data.ITEMS])
        self.db.executemany("INSERT INTO customers VALUES (?,?,?)", data.CUSTOMERS)
        self.db.executemany("INSERT INTO so_lines VALUES (?,?,?,?,?,?,?,?,?,?,?)", data.lines())
        self.legacy = self._totals(LEGACY_SQL)
        self.reset()

    def reset(self):
        with self.lock:
            self.merged: list[str] = []
            self.queue: list[str] = list(FIRST_QUEUE)
            self.sent_back: dict[str, str] = {}
            self.signed: list[str] = []

    def _totals(self, sql: str) -> dict:
        out = {}
        for key, (_, agg, _unit) in REPORTS.items():
            query = f"SELECT plant, month, ROUND({agg}, 2) AS v FROM ({sql}) GROUP BY plant, month"
            for row in self.db.execute(query):
                out[(key, row["plant"], row["month"])] = row["v"]
        return out

    def _cells(self, merged: set[str]) -> list[dict]:
        new = self._totals(new_sql(merged))
        cells = []
        for key in REPORTS:
            for plant, _ in data.PLANTS:
                for month in data.MONTHS:
                    old, now = self.legacy[(key, plant, month)], new.get((key, plant, month), 0)
                    cells.append({"report": key, "plant": plant, "month": month, "old": old, "new": now,
                                  "match": abs(old - now) < 0.005})
        return cells

    def state(self) -> dict:
        with self.lock:
            cells = self._cells(set(self.merged))
            reports = []
            for key, (name, _, unit) in REPORTS.items():
                mine = [c for c in cells if c["report"] == key]
                off = sum(not c["match"] for c in mine)
                reports.append({"key": key, "name": name, "unit": unit, "cells": mine, "differ": off,
                                "status": "Signed off" if key in self.signed
                                else f"{off} of {len(mine)} differ" if off else "Ready to sign off"})
            def card(k):
                report, title, author, note, sql = CHANGES[k]
                return {"key": k, "report": report, "title": title, "author": author, "note": note, "sql": sql}
            return {"months": data.MONTHS, "plants": [p for p, _ in data.PLANTS], "reports": reports,
                    "matching": sum(c["match"] for c in cells), "total": len(cells),
                    "queue": [card(k) for k in self.queue], "merged": [card(k) for k in self.merged],
                    "sent_back": [{**card(k), "reason": r} for k, r in self.sent_back.items()]}

    def _line_gaps(self, merged: set[str]) -> dict[str, set]:
        """For each order line, the things the new load counts differently from the old one."""
        def side(sql):
            return {r["line_id"]: r for r in self.db.execute(sql)}
        old, new = side(LEGACY_SQL), side(new_sql(merged))
        gaps = {}
        for line_id in old.keys() | new.keys():
            a, b = old.get(line_id), new.get(line_id)
            if a is None or b is None:
                gaps[line_id] = {"counted"}
            else:
                gaps[line_id] = {f for f in ("month", "pieces", "on_time") if a[f] != b[f]}
        return gaps

    def preview(self, key: str) -> dict:
        with self.lock:
            if key not in self.queue:
                raise Refused("That change is not waiting for review.")
            now, then = set(self.merged), set(self.merged) | {key}
            before, after = self._line_gaps(now), self._line_gaps(then)
            fixed, broke = [], []
            for line_id in sorted(before.keys() | after.keys()):
                b, a = before.get(line_id, set()), after.get(line_id, set())
                if b - a:
                    fixed.append(line_id)
                # on_time is left out: a wrong date can agree with the old flag by luck
                if (a - b) & {"counted", "month", "pieces"}:
                    broke.append(line_id)
            plants = sorted({self.db.execute("SELECT plant FROM so_lines WHERE line_id = ?", (i,)).fetchone()[0]
                             for i in broke})
            return {"key": key, "before": sum(c["match"] for c in self._cells(now)),
                    "after": sum(c["match"] for c in self._cells(then)), "total": len(self.legacy),
                    "lines_fixed": len(fixed), "lines_broken": len(broke), "broken_plants": plants}

    def merge(self, key: str):
        with self.lock:
            check = self.preview(key)
            if check["lines_broken"]:
                raise Refused(f"Not merged: {check['lines_broken']} order lines that are right today would "
                              f"move to the wrong month ({', '.join(check['broken_plants'])}). "
                              "Send it back with a note.")
            self.queue.remove(key)
            self.merged.append(key)

    def send_back(self, key: str, reason: str):
        with self.lock:
            if key not in self.queue:
                raise Refused("That change is not waiting for review.")
            if not reason.strip():
                raise Refused("Write one line for your teammate first.")
            self.queue.remove(key)
            self.sent_back[key] = reason.strip()[:300]
            if key == "minus5":
                self.queue.insert(0, "tz")

    def sign_off(self, report: str):
        with self.lock:
            if report not in REPORTS:
                raise Refused("No such report.")
            off = sum(not c["match"] for c in self._cells(set(self.merged)) if c["report"] == report)
            if off:
                raise Refused(f"Not signed: {off} figures still differ from the old report.")
            if report not in self.signed:
                self.signed.append(report)

    def lines_behind(self, report: str, plant: str, month: str) -> dict:
        """The order lines that the old and the new load count differently in one cell."""
        if report not in REPORTS:
            raise Refused("No such report.")
        value = {"revenue": "pieces * unit_price", "units": "pieces", "ontime": "on_time"}[report]
        with self.lock:
            def side(sql):
                q = f"SELECT line_id, {value} AS v FROM ({sql}) WHERE plant = ? AND month = ?"
                return {r["line_id"]: r["v"] for r in self.db.execute(q, (plant, month))}
            old, new = side(LEGACY_SQL), side(new_sql(set(self.merged)))
            ids = sorted(i for i in old.keys() | new.keys() if old.get(i) != new.get(i))
            rows = []
            for line_id in ids:
                r = self.db.execute(
                    "SELECT l.*, p.tz, i.name AS item, i.units_per_box, c.name AS customer, c.intercompany "
                    "FROM so_lines l JOIN plants p USING (plant) JOIN items i USING (item_id) "
                    "JOIN customers c USING (customer_id) WHERE line_id = ?", (line_id,)).fetchone()
                rows.append({"line_id": line_id, "item": r["item"], "customer": r["customer"],
                             "qty": f"{r['qty']} {r['unit']}", "status": r["status"],
                             "shipped_utc": r["shipped_utc"],
                             "plant_date": local_date(r["shipped_utc"], r["tz"]),
                             "requested": r["requested_ship"], "confirmed": r["confirmed_ship"],
                             "old": old.get(line_id), "new": new.get(line_id), "why": why(r, report)})
            return {"report": REPORTS[report][0], "plant": plant, "month": month, "lines": rows}


def why(r: sqlite3.Row, report: str) -> str:
    reasons = []
    if r["status"] == "Canceled":
        reasons.append("canceled line")
    if r["intercompany"]:
        reasons.append("sale to our own company")
    if r["unit"] == "box" and report != "ontime":
        reasons.append(f"ordered in boxes of {r['units_per_box']}")
    if local_date(r["shipped_utc"], r["tz"]) != r["shipped_utc"][:10]:
        reasons.append("UTC date is not the plant's date")
    if report == "ontime" and r["requested_ship"] != r["confirmed_ship"]:
        reasons.append("requested and confirmed dates differ")
    return ", ".join(reasons) or "counted in a different month"
