"""Loading a night's files and testing them. As in dbt, a check is a query for the failing rows."""

import re
import sqlite3
from dataclasses import dataclass

from .data import AGREED, cents, read_csv
from .trace import reads

MONEY = {"owed_before", "paid_out_today", "written_off_today", "principal_owed", "amount_due", "amount",
         "principal", "interest", "late_fee"}
WHOLE = MONEY | {"days_unpaid"}
PLAIN = {
    "amount": "the amount", "amount_due": "the amount due", "principal_owed": "the money still owed",
    "owed_before": "the money owed before", "paid_out_today": "the amount paid out",
    "written_off_today": "the amount written off", "principal": "the part that repays the loan",
    "interest": "the interest", "late_fee": "the late fee", "days_unpaid": "the days unpaid",
    "loan_id": "the loan number", "status": "the status word", "paper_missing": "the missing paper",
    "posted_on": "the date", "payment_id": "the payment number", "application_id": "the application number",
    "deposit_id": "the deposit number",
}
FILE_WORDS = {"loans": "loans", "payments": "payments", "applications": "applications", "deposits": "bank deposits"}


def _between(column, dollars):
    return f"{column} BETWEEN 0 AND {dollars * 100}"


_SIX_DIGITS = "loan_id GLOB '[0-9][0-9][0-9][0-9][0-9][0-9]'"

# What a value must satisfy: column -> SQL condition.
RULES = {
    "loans": {
        "loan_id": _SIX_DIGITS,
        "status": "status IN ('active', 'paid_off', 'written_off')",
        "owed_before": _between("owed_before", 200_000),
        "paid_out_today": _between("paid_out_today", 100_000),
        "written_off_today": _between("written_off_today", 200_000),
        "principal_owed": _between("principal_owed", 200_000),
        "amount_due": _between("amount_due", 10_000),
        "days_unpaid": "days_unpaid BETWEEN 0 AND 3650",
    },
    "payments": {
        "payment_id": "payment_id <> ''",
        "loan_id": _SIX_DIGITS,
        "amount": _between("amount", 10_000),
        "principal": _between("principal", 10_000),
        "interest": _between("interest", 2_000),
        "late_fee": _between("late_fee", 200),
    },
    "applications": {
        "application_id": "application_id <> ''",
        "status": "status IN ('waiting', 'approved', 'declined', 'withdrawn')",
        "paper_missing": "paper_missing IN ('', 'bank statement', 'tax return', 'photo ID')",
    },
    "deposits": {"deposit_id": "deposit_id <> ''", "amount": _between("amount", 1_000_000)},
}
KEYS = {"loans": "loan_id", "payments": "payment_id", "applications": "application_id", "deposits": "deposit_id"}


@dataclass(frozen=True)
class Cross:
    words: str
    sql: str
    kind: str  # "link", "money" (confirms sums against another source), "kept" or "row"
    table: str = ""


_PARTS = "principal + interest + late_fee"
_TOTALS_DIFFER = ("SELECT 1 WHERE (SELECT coalesce(sum(amount), 0) FROM payments)"
                  " <> (SELECT coalesce(sum(amount), 0) FROM deposits)")
CROSS = {
    "known_loan": Cross(
        "Every payment belongs to a known loan",
        "SELECT p.payment_id FROM payments p LEFT JOIN loans l ON l.loan_id = p.loan_id WHERE l.loan_id IS NULL",
        "link"),
    "balance": Cross(
        "Owed before, plus paid out, less principal paid, less written off, is what is owed now",
        "SELECT l.loan_id FROM loans l LEFT JOIN payments p ON p.loan_id = l.loan_id GROUP BY l.loan_id"
        " HAVING l.owed_before + l.paid_out_today - coalesce(sum(p.principal), 0) - l.written_off_today"
        " <> l.principal_owed", "money"),
    "carried": Cross(
        "Each loan starts the day owing what it owed on Monday night",
        "SELECT l.loan_id FROM loans l JOIN prior_loans m ON m.loan_id = l.loan_id"
        " WHERE l.owed_before <> m.principal_owed", "link"),
    "loans_kept": Cross(
        "Every loan of Monday night is still there",
        "SELECT m.loan_id FROM prior_loans m LEFT JOIN loans l ON l.loan_id = m.loan_id WHERE l.loan_id IS NULL",
        "kept", "loans"),
    "applications_kept": Cross(
        "Every application of Monday night is still there",
        "SELECT m.application_id FROM prior_applications m LEFT JOIN applications a"
        " ON a.application_id = m.application_id WHERE a.application_id IS NULL",
        "kept", "applications"),
    "bank": Cross(
        "Principal, interest and late fees of the day add up to what the bank received",
        f"SELECT 1 WHERE (SELECT coalesce(sum({_PARTS}), 0) FROM payments)"
        " <> (SELECT coalesce(sum(amount), 0) FROM deposits)", "money"),
    "row_amount": Cross(
        "Each payment's amount is its principal, interest and late fee",
        f"SELECT payment_id FROM payments WHERE amount <> {_PARTS}", "row"),
}


def _value(column, text):
    if column not in WHOLE:
        return text
    if column in MONEY and re.fullmatch(r"-?\d{1,12}(\.\d{1,2})?", text):
        return cents(text)
    if column not in MONEY and re.fullmatch(r"\d{1,6}", text):
        return int(text)
    return None


def load(db, files, prefix=""):
    """Put the agreed columns into tables. Returns {(table, column): why} for what did not arrive as agreed."""
    problems = {}
    for table, agreed in AGREED.items():
        header, rows = read_csv(files[table])
        db.execute(f"CREATE TABLE {prefix}{table} ({', '.join(agreed)})")
        values = [[_value(c, r.get(c) or "") if c in header else None for c in agreed] for r in rows]
        db.executemany(f"INSERT INTO {prefix}{table} VALUES ({', '.join('?' * len(agreed))})", values)
        for i, column in enumerate(agreed):
            if column not in header:
                problems[table, column] = f"{PLAIN[column]} is not in the {FILE_WORDS[table]} file"
            elif any(row[i] is None for row in values):
                problems[table, column] = (f"{PLAIN[column]} in the {FILE_WORDS[table]} file is empty"
                                           " or is not a number")
    return problems


def _fails(db, sql):
    return db.execute(sql).fetchone() is not None


def run(monday, tonight, day):
    """{(table, column): why} for everything that did not earn "good". Column "" is the file's rows."""
    db = sqlite3.connect(":memory:")
    load(db, monday, "prior_")
    blamed = load(db, tonight)
    for table, rules in RULES.items():
        for column, rule in rules.items():
            if (table, column) not in blamed and _fails(db, f"SELECT 1 FROM {table} WHERE NOT ({rule})"):
                blamed[table, column] = (f"{PLAIN[column]} in the {FILE_WORDS[table]} file is outside"
                                         " what was agreed")
    for table, key in KEYS.items():
        if _fails(db, f"SELECT 1 FROM {table} GROUP BY {key} HAVING count(*) > 1"):
            blamed[table, ""] = f"rows are in the {FILE_WORDS[table]} file twice"
    for table in ("payments", "deposits"):
        if _fails(db, f"SELECT 1 FROM {table} WHERE posted_on <> '{day}'"):
            blamed[table, ""] = f"rows in the {FILE_WORDS[table]} file belong to another day"
    blamed.update(_cross(db, dict(blamed)))
    db.close()
    return blamed


def _cross(db, own):
    schema = {**AGREED, "prior_loans": AGREED["loans"], "prior_applications": AGREED["applications"]}
    found = {}
    bank_agrees = False
    for name, check in CROSS.items():
        read = {(t, c) for t, c in reads(schema, check.sql) if not t.startswith("prior_")}
        tables = {t for t, _ in read}
        explained = [pair for pair in own if pair in read or (pair[1] == "" and pair[0] in tables)]
        if explained:
            # The fault already has a column to blame. Sums it would have confirmed stay unconfirmed.
            if check.kind == "money":
                for pair in read:
                    if pair[1] in MONEY and pair[0] == explained[0][0]:
                        found.setdefault(pair, f"it could not be checked, because {own[explained[0]]}")
            continue
        if not _fails(db, check.sql):
            bank_agrees = bank_agrees or name == "bank"
            continue
        why = f'the check "{check.words}" failed'
        if check.kind == "kept":
            found[check.table, ""] = why
        elif check.kind == "row" and bank_agrees and _fails(db, _TOTALS_DIFFER):
            # The bank vouches for the parts, so the amount is the column that is wrong.
            found["payments", "amount"] = why
        else:
            for pair in read:
                found.setdefault(pair, why)
            if check.kind == "money" and _fails(db, _TOTALS_DIFFER):
                # The day's total is off too, so rows may be missing, not only a value wrong.
                for table in tables:
                    found.setdefault((table, ""), why)
    return {pair: why for pair, why in found.items() if pair not in own}
