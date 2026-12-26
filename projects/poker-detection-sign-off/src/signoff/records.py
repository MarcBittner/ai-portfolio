"""One row per account: what the detectors measured, and how its case ended."""

import csv
import io
import math
import sqlite3
from pathlib import Path

Z = 1.645  # one-sided 95%
MAX_ROWS = 5000

# column: (label, unit, what it is)
SIGNALS = {
    "solver_rate": ("Solver match", "%", "Turn and river decisions that match the solver's first choice"),
    "solver_floor": ("Solver match, lowest likely", "%", "The same share, marked down for a short sample"),
    "decisions": ("Decisions seen", "", "Turn and river decisions in the sample"),
    "think_spread_ms": ("Spread of think time", "ms", "Standard deviation of the time taken to act"),
    "longest_session_h": ("Longest session", "h", "Longest session without a break of 20 minutes"),
    "one_way_share": ("Losses to one opponent", "%", "Share of all chips lost that went to one opponent"),
    "strong_folds": ("Strong hands folded to them", "", "Two pair or better folded to that same opponent"),
    "device_tables": ("Tables shared on one device", "", "Tables where another seat used the same device"),
    "new_device_withdrawals": ("Withdrawals after new device", "", "Withdrawals within an hour of a first login"),
    "vpn_logins": ("VPN logins", "", "Logins from a known VPN address"),
    "wallet_accounts": ("Accounts on one payout wallet", "", "Accounts that withdraw to the same wallet"),
    "bonus_share": ("Bonus share of deposits", "%", "Bonus money as a share of what was deposited"),
}
DERIVED = ("solver_rate", "solver_floor")
STORED = [name for name in SIGNALS if name not in DERIVED]
MONEY = ("taken_usdt", "withdrew_after_h")
VERDICTS = ("", "confirmed", "cleared")
APPEALS = ("", "upheld", "overturned")
SAMPLE = Path(__file__).parent / "data" / "accounts.csv"


class RecordError(ValueError):
    pass


class Records(sqlite3.Connection):
    columns: set
    learning: tuple
    judging: tuple
    judging_weeks: int
    size: int


def floor(right, checked):
    """Lower end of the Wilson interval, or None with nothing checked."""
    if not checked:
        return None
    p, z2 = right / checked, Z * Z
    spread = math.sqrt(p * (1 - p) / checked + z2 / (4 * checked * checked))
    return max(0.0, (p + z2 / (2 * checked) - Z * spread) / (1 + z2 / checked))


def _number(row, name, line):
    text = (row.get(name) or "").strip()
    if not text:
        return None
    try:
        value = float(text)
    except ValueError:
        value = math.nan
    if not math.isfinite(value) or not 0 <= value <= 1e12:
        raise RecordError(f"line {line}: {name} must be a number from 0 up, not “{text[:30]}”")
    return value


def read_csv(text):
    text = text.lstrip("\ufeff")
    if not text.strip():
        raise RecordError("The file is empty.")
    try:
        reader = csv.DictReader(io.StringIO(text))
        header = [(h or "").strip().lower() for h in reader.fieldnames or []]
        reader.fieldnames = header
        for name in ("account", "week"):
            if name not in header:
                raise RecordError(f"The first line must name the columns, and there is no column “{name}”.")
        if len(set(header)) < len(header):
            raise RecordError("The first line names a column twice.")
        rows, seen = [], set()
        for row in reader:
            line = reader.line_num
            if len(rows) >= MAX_ROWS:
                raise RecordError(f"The file has more than {MAX_ROWS} accounts.")
            rows.append(_row(row, line, seen))
    except csv.Error as error:
        raise RecordError(f"The file is not readable as CSV: {error}") from error
    return {"columns": set(header), "rows": rows}


def _row(row, line, seen):
    account = (row["account"] or "").strip()
    if not account or len(account) > 60:
        raise RecordError(f"line {line}: account must have 1 to 60 characters")
    if account in seen:
        raise RecordError(f"line {line}: account “{account}” is there twice, and one row per account is needed")
    seen.add(account)
    week = _number(row, "week", line)
    if week is None or week != int(week):
        raise RecordError(f"line {line}: week must be a whole number")
    out = {"account": account, "week": int(week)}
    for name, allowed in (("verdict", VERDICTS), ("appeal", APPEALS)):
        value = (row.get(name) or "").strip().lower()
        if value not in allowed:
            raise RecordError(f"line {line}: {name} must be {allowed[1]}, {allowed[2]} or empty")
        out[name] = value
    if out["appeal"] and out["verdict"] != "confirmed":
        raise RecordError(f"line {line}: an appeal needs a confirmed verdict first")
    for name in (*STORED, "solver_matches", *MONEY):
        out[name] = _number(row, name, line)
    decisions, matches = out["decisions"], out.pop("solver_matches")
    if matches is not None and matches > (decisions or 0):
        raise RecordError(f"line {line}: solver_matches is larger than decisions")
    known = matches is not None and decisions
    out["solver_rate"] = 100 * matches / decisions if known else None
    out["solver_floor"] = 100 * floor(matches, decisions) if known else None
    return out


def load(data):
    rows = data["rows"]
    weeks = sorted({r["week"] for r in rows})
    if len(weeks) < 2:
        raise RecordError("Accounts from two different weeks are needed: "
                          "the earlier half sets thresholds, the later half judges them.")
    db = sqlite3.connect(":memory:", factory=Records, check_same_thread=False)
    names = ["account", "week", "verdict", "appeal", *SIGNALS, *MONEY]
    kinds = {"account": "TEXT", "verdict": "TEXT", "appeal": "TEXT", "week": "INTEGER"}
    db.execute("CREATE TABLE accounts (" + ", ".join(n + " " + kinds.get(n, "REAL") for n in names) + ")")
    db.executemany("INSERT INTO accounts VALUES (" + ", ".join(":" + n for n in names) + ")", rows)
    db.columns = set(data["columns"])
    if {"decisions", "solver_matches"} <= db.columns:
        db.columns |= set(DERIVED)
    half = len(weeks) // 2
    db.learning, db.judging = (weeks[0], weeks[half - 1]), (weeks[half], weeks[-1])
    db.judging_weeks = len(weeks) - half
    db.size = len(rows)
    return db
