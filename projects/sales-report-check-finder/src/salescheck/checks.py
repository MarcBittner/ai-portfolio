"""Five checks. Each learns its limit from clean days with one query and returns failing rows with another.

`history` holds the days a limit is learned from, `judged` the days being checked, `feed` the rows as they arrived.
"""

import sqlite3
import threading
from dataclasses import dataclass

from salescheck import data


@dataclass(frozen=True)
class Check:
    id: str
    sentence: str
    learn: str
    find: str
    error: str = ""  # the planted error whose rows this check can point at, and so repair


CHECKS = (
    Check(
        "quiet",
        "No store goes without sales for longer than it did before.",
        """SELECT store, CAST(max(quiet) AS INT) AS days_allowed FROM (
  SELECT s.store, julianday(h.day) - julianday((SELECT max(sold_on) FROM feed f
           WHERE f.store = s.store AND f.sold_on <= h.day)) AS quiet
  FROM (SELECT DISTINCT store FROM feed WHERE sold_on IN history) s, history h
) GROUP BY store""",
        """SELECT * FROM (
  SELECT l.store, j.day, CAST(julianday(j.day) - julianday((SELECT max(sold_on) FROM feed f
           WHERE f.store = l.store AND f.sold_on <= j.day)) AS INT) AS quiet_days, l.days_allowed
  FROM limits l, judged j
) WHERE quiet_days > days_allowed ORDER BY day, store""",
        "silent",
    ),
    Check(
        "repeat",
        "Each line of a receipt is loaded only once.",
        """SELECT max(n) AS copies_allowed FROM (
  SELECT count(*) AS n FROM feed WHERE sold_on IN history GROUP BY receipt, line)""",
        """SELECT receipt, line, sold_on, store, amount_cents, count(*) AS copies
FROM feed WHERE sold_on IN judged
GROUP BY receipt, line HAVING count(*) > (SELECT copies_allowed FROM limits)
ORDER BY sold_on, receipt, line""",
        "double",
    ),
    Check(
        "price",
        "A product's price in a country stays near what it sold for before.",
        """SELECT product, country, min(unit_cents) * 0.8 AS lowest, max(unit_cents) * 1.2 AS highest
FROM feed WHERE sold_on IN history GROUP BY product, country""",
        """SELECT f.receipt, f.line, f.sold_on, f.store, f.product, f.unit_cents, f.amount_cents
FROM feed f JOIN limits l USING (product, country)
WHERE f.sold_on IN judged AND (f.unit_cents < l.lowest OR f.unit_cents > l.highest)
ORDER BY f.sold_on, f.receipt, f.line""",
        "pesos",
    ),
    Check(
        "lines",
        "The number of sale lines in a day stays in the usual range.",
        """SELECT min(n) * 0.75 AS lowest, max(n) * 1.2 AS highest FROM (
  SELECT count(*) AS n FROM feed WHERE sold_on IN history GROUP BY sold_on)""",
        """SELECT j.day, count(f.receipt) AS sale_lines FROM judged j LEFT JOIN feed f ON f.sold_on = j.day
GROUP BY j.day
HAVING sale_lines < (SELECT lowest FROM limits) OR sale_lines > (SELECT highest FROM limits)
ORDER BY j.day""",
    ),
    Check(
        "takings",
        "A day's takings stay within 25% of the average day.",
        """SELECT avg(t) * 0.75 AS lowest, avg(t) * 1.25 AS highest FROM (
  SELECT sum(amount_cents) AS t FROM feed WHERE sold_on IN history GROUP BY sold_on)""",
        """SELECT sold_on AS day, sum(amount_cents) AS takings_cents FROM feed WHERE sold_on IN judged
GROUP BY sold_on
HAVING takings_cents < (SELECT lowest FROM limits) OR takings_cents > (SELECT highest FROM limits)
ORDER BY sold_on""",
    ),
)

ERRORS = {
    "double": "A day loaded twice",
    "silent": "A store's sales stopped arriving",
    "pesos": "Pesos counted as dollars",
}


def money(cents: float) -> str:
    return f"${cents / 100:,.2f}"


def nice_day(iso: str) -> str:
    return f"{ {'09': 'Sep', '10': 'Oct', '11': 'Nov'}[iso[5:7]] } {int(iso[8:])}"


class Shop:
    def __init__(self) -> None:
        self.db = sqlite3.connect(":memory:", check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.lock = threading.Lock()
        data.build(self.db)
        months = " UNION ALL ".join(f"SELECT {data.COLUMNS} FROM {t}" for t in data.MONTHS.values())
        self.db.execute(f"CREATE TABLE feed AS {months}")
        self.db.execute("CREATE INDEX feed_store ON feed (store, sold_on)")
        self.db.execute("CREATE INDEX feed_day ON feed (sold_on)")
        self.db.execute("CREATE TABLE history (day TEXT PRIMARY KEY)")
        self.db.execute("CREATE TABLE judged (day TEXT PRIMARY KEY)")
        days = [r[0] for r in self.db.execute("SELECT DISTINCT sold_on FROM feed ORDER BY 1")]
        self.clean_days = [d for d in days if d < "2026-11"]
        self.november = [d for d in days if d >= "2026-11"]
        self.clean_alarms = self._clean_alarms()

    def _days(self, table: str, days: list[str]) -> None:
        self.db.execute(f"DELETE FROM {table}")
        self.db.executemany(f"INSERT INTO {table} VALUES (?)", [(d,) for d in days])

    def _learn(self, check: Check, history: list[str]) -> None:
        self._days("history", history)
        self.db.execute("DROP TABLE IF EXISTS limits")
        self.db.execute(f"CREATE TABLE limits AS {check.learn}")

    def _find(self, check: Check, judged: list[str]) -> list[sqlite3.Row]:
        self._days("judged", judged)
        return self.db.execute(check.find).fetchall()

    def limits(self, check_id: str, history: list[str]) -> list[tuple]:
        check = next(c for c in CHECKS if c.id == check_id)
        with self.lock:
            self._learn(check, history)
            return [tuple(r) for r in self.db.execute("SELECT * FROM limits")]

    def _clean_alarms(self) -> dict[str, list[str]]:
        """Leave one day out: learn from the other clean days, then try the check on that day."""
        alarms = {c.id: [] for c in CHECKS}
        for check in CHECKS:
            for day in self.clean_days:
                self._learn(check, [d for d in self.clean_days if d != day])
                if self._find(check, [day]):
                    alarms[check.id].append(day)
        return alarms

    def _one(self, sql: str, *args) -> int:
        return self.db.execute(sql, args).fetchone()[0] or 0

    def _errors(self) -> dict[str, dict]:
        """What each planted error did to November's total, and which rows it touched."""
        db, double = self.db, data.DOUBLE_LOADED_DAY.isoformat()
        peso = (data.PESO_COUNTRY, data.PESOS_FROM.isoformat())
        peso_rows = db.execute(
            "SELECT receipt, line, amount_cents FROM sales_november WHERE country = ? AND sold_on >= ?", peso
        ).fetchall()
        return {
            "double": {
                "moved": self._one("SELECT sum(amount_cents) / 2 FROM sales_november WHERE sold_on = ?", double),
                "keys": {tuple(r) for r in db.execute(
                    "SELECT receipt, line FROM sales_november WHERE sold_on = ?", (double,))},
            },
            "silent": {
                "moved": -self._one("SELECT sum(amount_cents) FROM resent"),
                "keys": {tuple(r) for r in db.execute("SELECT store, sold_on FROM resent")},
            },
            "pesos": {
                "moved": sum(r["amount_cents"] - r["amount_cents"] // data.PESOS_PER_DOLLAR for r in peso_rows),
                "keys": {(r["receipt"], r["line"]) for r in peso_rows},
            },
        }

    def _repair(self, check: Check, rows: list[sqlite3.Row]) -> int:
        """Change to the total once somebody acts on the rows this check returned."""
        if check.id == "repeat":
            return -sum((r["copies"] - 1) * r["amount_cents"] for r in rows)
        if check.id == "price":
            return -sum(r["amount_cents"] - r["amount_cents"] // data.PESOS_PER_DOLLAR for r in rows)
        if check.id == "quiet":
            return sum(
                self._one("SELECT sum(amount_cents) FROM resent WHERE store = ? AND sold_on = ?", r["store"], r["day"])
                for r in rows
            )
        return 0

    def _learned(self, check: Check) -> str:
        """The limit in words, from the `limits` table that `_learn` just filled."""
        rows = self.db.execute("SELECT * FROM limits").fetchall()
        if check.id == "repeat":
            n = rows[0]["copies_allowed"]
            return f"{n} copy of each line: the most any line had in September and October."
        if check.id == "quiet":
            every = sum(1 for r in rows if r["days_allowed"] == 0)
            rest = ", ".join(f"{r['store']} up to {r['days_allowed']} day" for r in rows if r["days_allowed"])
            return f"{every} stores sold every day. Allowed gap: {rest} (closed Sundays), others none."
        if check.id == "price":
            r = next(r for r in rows if r["product"] == "Kettle" and r["country"] == data.PESO_COUNTRY)
            return (f"{len(rows)} ranges, one per product and country, with 20% slack. "
                    f"Kettle in Mexico: {money(r['lowest'])} to {money(r['highest'])}.")
        if check.id == "lines":
            return (f"{rows[0]['lowest']:.0f} to {rows[0]['highest']:.0f} sale lines a day: the quietest clean day less 25% "
                    "to the busiest (a sale day) plus 20%.")
        return f"{money(rows[0]['lowest'])} to {money(rows[0]['highest'])} a day."

    @staticmethod
    def _describe(check: Check, r: sqlite3.Row) -> str:
        if check.id == "quiet":
            n = r["quiet_days"]
            return f"{nice_day(r['day'])}, {r['store']}: no sales for {n} day{'s' if n > 1 else ''}"
        if check.id == "repeat":
            return f"{nice_day(r['sold_on'])}, {r['store']}, receipt {r['receipt']} line {r['line']}: " \
                   f"loaded {r['copies']} times, {money(r['amount_cents'])}"
        if check.id == "price":
            return f"{nice_day(r['sold_on'])}, {r['store']}, {r['product']}: {money(r['unit_cents'])} each"
        if check.id == "lines":
            return f"{nice_day(r['day'])}: {r['sale_lines']} sale lines"
        return f"{nice_day(r['day'])}: {money(r['takings_cents'])}"

    def sample(self) -> dict:
        with self.lock:
            return {
                "rows": self._one("SELECT count(*) FROM feed"),
                "months": [
                    {"name": name, "rows": self._one(f"SELECT count(*) FROM {table}")}
                    for name, table in zip(("September", "October", "November"), data.MONTHS.values())
                ],
                "november_cents": self._one("SELECT sum(amount_cents) FROM sales_november"),
            }

    def run(self, keep: list[str] | None) -> dict:
        useless = {c for c, days in self.clean_alarms.items() if days}
        kept = {c.id for c in CHECKS if c.id not in useless} if keep is None else set(keep)
        sales_days = {d.isoformat() for d in data.SALE_DAYS}
        with self.lock:
            errors = self._errors()
            before = self._one("SELECT sum(amount_cents) FROM sales_november")
            after, caught_by, checks = before, {}, []
            for check in CHECKS:
                self._learn(check, self.clean_days)
                learned = self._learned(check)
                rows = self._find(check, self.november)
                error = errors.get(check.error)
                hit = False
                if error:
                    first, second = ("store", "day") if check.id == "quiet" else ("receipt", "line")
                    hit = any((r[first], r[second]) in error["keys"] for r in rows)
                if hit and check.id in kept:
                    after += self._repair(check, rows)
                    caught_by[check.error] = check.sentence
                flagged = sorted({r["day"] if "day" in r.keys() else r["sold_on"] for r in rows})  # noqa: SIM118 (a sqlite Row tests values with `in`)
                item = {
                    "id": check.id,
                    "sentence": check.sentence,
                    "learned": learned,
                    "kept": check.id in kept,
                    "useless": check.id in useless,
                    "clean_days": len(self.clean_days),
                    "false_alarm_days": len(self.clean_alarms[check.id]),
                    "flagged": len(rows),
                    "flagged_days": flagged,
                    "sale_day_alarms": len(sales_days & set(flagged)),
                    "examples": [self._describe(check, r) for r in rows[:5]],
                    "caught": ERRORS[check.error] if hit else "",
                    "moved_cents": error["moved"] if hit else 0,
                    "query": f"-- learn the limit from the clean days\n{check.learn};\n\n"
                             f"-- rows that fail it\n{check.find};",
                }
                if check.id == "lines":
                    row = self.db.execute("SELECT * FROM limits").fetchone()
                    item["series"] = {
                        "lowest": row["lowest"],
                        "highest": row["highest"],
                        "days": [
                            {"day": r[0], "lines": r[1], "sale": r[0] in sales_days}
                            for r in self.db.execute("SELECT sold_on, count(*) FROM feed GROUP BY 1 ORDER BY 1")
                        ],
                    }
                checks.append(item)
            return {
                "report": {
                    "before_cents": before,
                    "after_cents": after,
                    "true_cents": before - sum(e["moved"] for e in errors.values()),
                    "errors": [
                        {"name": ERRORS[k], "moved_cents": e["moved"], "caught": k in caught_by,
                         "by": caught_by.get(k, "")}
                        for k, e in errors.items()
                    ],
                },
                "checks": checks,
            }
