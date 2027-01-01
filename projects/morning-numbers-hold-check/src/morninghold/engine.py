"""The twelve numbers, what each depends on, which are held, and the repair."""

import json
import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime
from functools import cache

from . import checks
from .data import AGREED, TUESDAY, cents, dollars, read_csv, write_csv
from .steps import NUMBERS, STEPS
from .trace import reads

SCHEMA = {**AGREED, **{name: list(step.columns) for name, step in STEPS.items()}}
READINGS = {
    "same": ("the same as before under a new name", None),
    "without_fee": ("the payment without the late fee", "late_fee"),
    "without_interest": ("the payment without the interest", "interest"),
}
WHO = "the visitor at the screen"


def _resolve(pairs):
    found = set()
    for table, column in pairs:
        if table in STEPS:
            step = STEPS[table]
            found |= _resolve(reads(SCHEMA, step.select("count(*)")))
            if column:
                found |= _resolve(reads(SCHEMA, step.select(step.columns[column])))
        else:
            found |= {(table, column), (table, "")}
    return found


@cache
def depends(key):
    """The file columns a number depends on; column "" stands for the file's rows."""
    return frozenset(_resolve(reads(SCHEMA, NUMBERS[key].sql)))


def values(files):
    db = sqlite3.connect(":memory:")
    checks.load(db, files)
    for name, step in STEPS.items():
        db.execute(f"CREATE TABLE {name} AS {step.sql}")
    found = {key: db.execute(number.sql).fetchone()[0] for key, number in NUMBERS.items()}
    db.close()
    return found


@dataclass
class Result:
    blamed: dict
    held: dict  # number -> the blamed (table, column) pairs it depends on


def evaluate(monday, tonight, day=TUESDAY):
    blamed = checks.run(monday, tonight, day)
    held = {key: sorted(depends(key) & blamed.keys()) for key in NUMBERS}
    return Result(blamed, {key: pairs for key, pairs in held.items() if pairs})


def usual_way(blamed):
    """Hold everything built from a file that failed a check."""
    failed = {table for table, _ in blamed}
    return {key for key in NUMBERS if failed & {table for table, _ in depends(key)}}


def repaired(files, reading):
    """The night's files with `amount` rebuilt from `amount_received` under one reading of it."""
    extra = READINGS[reading][1]
    header, rows = read_csv(files["payments"])
    for row in rows:
        row["amount"] = dollars(cents(row["amount_received"]) + (cents(row[extra]) if extra else 0))
    return {**files, "payments": write_csv([*header, "amount"], rows)}


def _sums(files):
    """For one set of files: what the payments add up to, the bank's total, and rows that do not match."""
    db = sqlite3.connect(":memory:")
    checks.load(db, files)
    total = db.execute("SELECT coalesce(sum(amount), 0) FROM payments").fetchone()[0]
    bank = db.execute(NUMBERS["bank"].sql).fetchone()[0]
    off = db.execute(checks.CROSS["row_amount"].sql).fetchall()
    db.close()
    return total, bank, len(off)


def _call_list_errors(files):
    """Loans the call list would get wrong, judged by the parts of each payment that the bank confirms."""
    db = sqlite3.connect(":memory:")
    checks.load(db, files)
    db.execute(f"CREATE TABLE paid AS {STEPS['paid'].sql}")
    rows = db.execute(
        "SELECT q.short, coalesce(sum(p.principal + p.interest + p.late_fee), 0) < l.amount_due"
        " FROM paid q JOIN loans l ON l.loan_id = q.loan_id LEFT JOIN payments p ON p.loan_id = l.loan_id"
        " WHERE l.status = 'active' GROUP BY l.loan_id").fetchall()
    db.close()
    return sum(1 for short, really in rows if short and not really), sum(
        1 for short, really in rows if really and not short)


def money(value):
    sign = "-" if value < 0 else ""
    return f"{sign}${abs(value) // 100:,}.{abs(value) % 100:02d}"


def shown(key, value):
    unit = NUMBERS[key].unit
    if unit == "money":
        return money(value)
    if unit == "share":
        return f"{value // 10}.{value % 10}%"
    return f"{value:,}"


class Desk:
    """One visitor's morning: what is published, and the log of repairs."""

    def __init__(self, monday, tonight):
        self.monday, self.tonight = monday, tonight
        self.db = sqlite3.connect(":memory:", check_same_thread=False, isolation_level=None)
        self.db.execute("CREATE TABLE published (key TEXT PRIMARY KEY, value INTEGER, night TEXT)")
        self.db.execute("CREATE TABLE loaded (file TEXT, night TEXT, reading TEXT, PRIMARY KEY (file, night))")
        self.db.execute("CREATE TABLE repair_log (file TEXT, night TEXT, reading TEXT, outcome TEXT, entry TEXT,"
                        " PRIMARY KEY (file, night, reading, outcome))")
        self.db.executemany("INSERT INTO published VALUES (?, ?, 'Monday')", values(monday).items())
        self.checked = False
        self.result = None

    def published(self):
        rows = self.db.execute("SELECT key, value, night FROM published").fetchall()
        return {key: {"value": value, "night": night} for key, value, night in rows}

    def snapshot(self):
        return json.dumps(self.published(), sort_keys=True).encode()

    def log(self):
        return [json.loads(e) for (e,) in self.db.execute("SELECT entry FROM repair_log ORDER BY rowid")]

    def loaded(self):
        row = self.db.execute("SELECT reading FROM loaded WHERE file = 'payments' AND night = ?",
                              (TUESDAY,)).fetchone()
        return row[0] if row else None

    def _publish(self, files, result):
        tonight = values(files)
        self.db.executemany("UPDATE published SET value = ?, night = 'Tuesday' WHERE key = ?",
                            [(tonight[k], k) for k in NUMBERS if k not in result.held])

    def _transaction(self, work):
        self.db.execute("BEGIN")
        try:
            work()
        except BaseException:
            self.db.execute("ROLLBACK")
            raise
        self.db.execute("COMMIT")

    def check(self):
        if self.checked:
            return
        result = evaluate(self.monday, self.tonight)
        self._transaction(lambda: self._publish(self.tonight, result))
        self.result, self.checked = result, True

    def sentence(self):
        good = sum(row["night"] == "Tuesday" for row in self.published().values())
        total = len(NUMBERS)
        if good == total:
            return f"All {total} numbers are good from last night."
        return (f"{good} of {total} numbers are good from last night. "
                f"{total - good} are held and still show Monday's.")

    def _log(self, reading, outcome, sums, bank):
        entry = {"file": "payments", "night": TUESDAY, "who_said_yes": WHO, "reading": READINGS[reading][0],
                 "when": datetime.now(UTC).isoformat(timespec="seconds"), "outcome": outcome,
                 "bank_total": money(bank),
                 "sums": {READINGS[r][0]: money(total) for r, total in sums.items()}}
        self.db.execute("INSERT OR IGNORE INTO repair_log VALUES ('payments', ?, ?, ?, ?)",
                        (TUESDAY, reading, outcome, json.dumps(entry)))

    def repair(self, reading):
        if self.loaded():
            return {"outcome": "already", "message": "This night is already loaded. Nothing changed."}
        self.check()
        held = len(self.result.held)
        tried = {r: repaired(self.tonight, r) for r in READINGS}
        found = {r: _sums(files) for r, files in tried.items()}
        sums = {r: total for r, (total, _, _) in found.items()}
        bank = found[reading][1]
        fits = [r for r, (total, bank_total, off) in found.items() if total == bank_total and not off]
        short = bank - sums[reading]
        stays = f"Nothing was loaded, the {held} numbers stay held."
        if reading in fits and len(fits) > 1:
            self._log(reading, "cannot tell apart", sums, bank)
            return {"outcome": "ambiguous", "short": short,
                    "message": f"Last night's payments cannot tell these two apart. Ask the vendor. {stays}"}
        if reading not in fits:
            called, left = _call_list_errors(tried[reading])
            gap = (f"{money(short)} short of the bank" if short > 0 else
                   f"{money(-short)} more than the bank received" if short < 0 else
                   "The total matches the bank, but single payments do not")
            cost = (f" With it, {called} borrowers who had paid in full would be on today's call list." if called
                    else f" With it, {left} borrowers who still owe would be left off today's call list." if left
                    else "")
            self._log(reading, "refused", sums, bank)
            return {"outcome": "refused", "short": short, "wrongly_called": called, "wrongly_left": left,
                    "message": f"{gap}. {stays}{cost}"}
        result = evaluate(self.monday, tried[reading])

        def load():
            self.db.execute("INSERT INTO loaded VALUES ('payments', ?, ?)", (TUESDAY, reading))
            self._publish(tried[reading], result)
            self._log(reading, "loaded", sums, bank)

        self._transaction(load)
        self.result = result
        return {"outcome": "loaded", "short": 0,
                "message": f"Adds up to the cent. Loaded; {self.sentence()[0].lower()}{self.sentence()[1:]}"}
