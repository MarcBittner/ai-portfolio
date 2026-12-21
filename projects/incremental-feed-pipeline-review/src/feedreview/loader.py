"""Runs a pipeline config against three days of fictional custodian position files in SQLite.

Source rows carry the day they arrived. Day 2 has corrections, new positions, a repeated line and
two bad rows; day 3 has corrections and one negative value. After day 3 the job is retried once from
the day-2 watermark, as an orchestrator would after a crash before the watermark was saved."""

from __future__ import annotations

import hashlib
import random
import sqlite3

from . import domain

CURRENCIES = ("USD", "EUR", "GBP", "JPY", "CHF")
COLS = "account_id, security_id, qty, market_value, currency"
RULES = {
    "security_not_null": "security_id IS NOT NULL",
    "qty_non_negative": "qty >= 0",
    "value_non_negative": "market_value >= 0",
    "currency_known": "currency IN ('USD','EUR','GBP','JPY','CHF')",
}


def source_rows() -> list[tuple]:
    rnd = random.Random(7)
    rows = []

    def row(day, acct, sec, qty=None, cur=None, value=None):
        qty = rnd.randint(10, 900) if qty is None else qty
        value = round(qty * rnd.uniform(5, 140), 2) if value is None else value
        rows.append((day, f"A{acct:03d}", sec, qty, value, cur or rnd.choice(CURRENCIES)))

    for a in range(1, 31):
        for s in range(1, 5):
            row(1, a, f"S{s}")
    for a in range(1, 13):
        row(2, a, "S1")
        row(2, a, "S2")
    for a in range(31, 34):
        for s in range(1, 3):
            row(2, a, f"S{s}")
    row(2, 5, "S3")
    row(2, 5, "S3")
    row(2, 40, None)
    row(2, 41, "S1", cur="XXX")
    for a in range(10, 25):
        row(3, a, "S4")
    row(3, 42, "S2", value=-1500.0)
    return rows


def _setup(db: sqlite3.Connection, keyed: bool) -> None:
    db.execute("CREATE TABLE src (seq INTEGER PRIMARY KEY, day INT, account_id TEXT, security_id TEXT,"
               " qty INT, market_value REAL, currency TEXT)")
    db.executemany("INSERT INTO src (day, account_id, security_id, qty, market_value, currency)"
                   " VALUES (?,?,?,?,?,?)", source_rows())
    pk = ", PRIMARY KEY (account_id, security_id)" if keyed else ""
    db.execute(f"CREATE TABLE tgt (account_id TEXT, security_id TEXT, qty INT, market_value REAL,"
               f" currency TEXT{pk})")
    db.execute("CREATE TABLE quarantine (account_id TEXT, security_id TEXT, qty INT,"
               " market_value REAL, currency TEXT)")


def _predicate(cfg: dict) -> str:
    names = [n.strip() for n in cfg.get("quality.checks", "").split(",") if n.strip()]
    return " AND ".join(f"({RULES[n]})" for n in names if n in RULES) or "1"


def _load(db, cfg, since: int, upto: int, keyed: bool, stats: dict) -> None:
    incremental = cfg.get("ingest.mode") == "incremental" and bool(cfg.get("ingest.watermark"))
    lo = since if incremental else 0
    if not incremental:
        db.execute("DELETE FROM tgt")
    window = f"day > {lo} AND day <= {upto}"
    stats["scanned"] += db.execute(f"SELECT COUNT(*) FROM src WHERE {window}").fetchone()[0]
    ok = _predicate(cfg)
    bad = db.execute(f"SELECT COUNT(*) FROM src WHERE {window} AND NOT ({ok})").fetchone()[0]
    if cfg.get("quality.on_fail") == "quarantine":
        db.execute(f"INSERT INTO quarantine SELECT {COLS} FROM src WHERE {window} AND NOT ({ok})")
        stats["quarantined"] += bad
    else:
        stats["dropped"] += bad
    latest = (f"SELECT {COLS}, ROW_NUMBER() OVER (PARTITION BY account_id, security_id"
              f" ORDER BY seq DESC) AS rn FROM src WHERE {window} AND ({ok})")
    if keyed:
        before = db.total_changes
        db.execute(f"INSERT INTO tgt SELECT {COLS} FROM ({latest}) WHERE rn = 1 ON CONFLICT"
                   " (account_id, security_id) DO UPDATE SET qty = excluded.qty,"
                   " market_value = excluded.market_value, currency = excluded.currency")
        stats["written"] += db.total_changes - before
    else:
        before = db.total_changes
        db.execute(f"INSERT INTO tgt SELECT {COLS} FROM src WHERE {window} AND ({ok})")
        stats["written"] += db.total_changes - before


def _snapshot(db) -> str:
    rows = db.execute("SELECT * FROM tgt ORDER BY 1, 2, 3, 4, 5").fetchall()
    return hashlib.sha256(repr(rows).encode()).hexdigest()[:12]


def run(artifact: str) -> dict:
    cfg = domain.settings(artifact)
    keyed = bool(cfg.get("curated.key")) and cfg.get("curated.merge") == "upsert"
    db = sqlite3.connect(":memory:")
    _setup(db, keyed)
    days = []
    for day in (1, 2, 3):
        stats = {"scanned": 0, "written": 0, "quarantined": 0, "dropped": 0}
        _load(db, cfg, day - 1, day, keyed, stats)
        days.append({"day": day, **stats, "target_rows": db.execute("SELECT COUNT(*) FROM tgt").fetchone()[0]})
    final = _snapshot(db)
    stats = {"scanned": 0, "written": 0, "quarantined": 0, "dropped": 0}
    _load(db, cfg, 2, 3, keyed, stats)
    return {
        "days": days,
        "rows_scanned": sum(d["scanned"] for d in days),
        "rows_written": sum(d["written"] for d in days),
        "target_rows": days[-1]["target_rows"],
        "duplicate_keys": db.execute("SELECT COUNT(*) FROM (SELECT 1 FROM tgt GROUP BY account_id,"
                                     " security_id HAVING COUNT(*) > 1)").fetchone()[0],
        "bad_rows_in_target": db.execute(f"SELECT COUNT(*) FROM tgt WHERE NOT ({RULES_ALL})").fetchone()[0],
        "quarantined": sum(d["quarantined"] for d in days),
        "dropped_silently": sum(d["dropped"] for d in days),
        "retry_safe": _snapshot(db) == final,
        "snapshot": final,
    }


RULES_ALL = " AND ".join(f"({r})" for r in RULES.values())
