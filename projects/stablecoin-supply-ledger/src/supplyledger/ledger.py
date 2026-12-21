from __future__ import annotations

import sqlite3
import threading

from .feed import FINALITY, FRESHNESS_TARGET, TIP_LAG, Feed

SCHEMA = """
CREATE TABLE events(
  id TEXT PRIMARY KEY, chain TEXT NOT NULL, block INTEGER NOT NULL, kind TEXT NOT NULL,
  account TEXT NOT NULL, counterparty TEXT NOT NULL, amount INTEGER NOT NULL CHECK (amount > 0),
  status TEXT NOT NULL CHECK (status IN ('pending','final','orphaned')), late INTEGER NOT NULL DEFAULT 0);
CREATE TABLE heads(chain TEXT PRIMARY KEY, height INTEGER NOT NULL);
"""

DELTAS = """
SELECT chain, account, CASE kind WHEN 'burn' THEN -amount ELSE amount END AS d, status FROM events
  WHERE kind IN ('mint','yield','burn')
UNION ALL SELECT chain, account, -amount, status FROM events WHERE kind = 'transfer'
UNION ALL SELECT chain, counterparty, amount, status FROM events WHERE kind = 'transfer'
"""


class Ledger:
    def __init__(self) -> None:
        self.db = sqlite3.connect(":memory:", check_same_thread=False)
        self.db.executescript(SCHEMA)
        self.lock = threading.Lock()
        self.outcomes = {"inserted": 0, "duplicate_ignored": 0, "orphaned_by_reorg": 0, "late_backfilled": 0,
                         "finalized": 0}

    def head(self, chain: str) -> int:
        row = self.db.execute("SELECT height FROM heads WHERE chain=?", (chain,)).fetchone()
        return row[0] if row else 0

    def ingest(self, msg: dict) -> None:
        chain = msg["chain"]
        if msg["type"] == "head":
            self.db.execute("INSERT INTO heads VALUES(?,?) ON CONFLICT(chain) DO UPDATE SET height=excluded.height",
                            (chain, msg["height"]))
            cur = self.db.execute("UPDATE events SET status='final' WHERE chain=? AND status='pending' AND block<=?",
                                  (chain, msg["height"] - FINALITY[chain]))
            self.outcomes["finalized"] += cur.rowcount
        elif msg["type"] == "reorg":
            cur = self.db.execute("UPDATE events SET status='orphaned' WHERE chain=? AND status='pending' AND block>=?",
                                  (chain, msg["from_block"]))
            self.outcomes["orphaned_by_reorg"] += cur.rowcount
        else:
            is_late = msg["block"] <= self.head(chain) - FINALITY[chain]
            cur = self.db.execute(
                "INSERT OR IGNORE INTO events VALUES(?,?,?,?,?,?,?,?,?)",
                (msg["id"], chain, msg["block"], msg["kind"], msg["account"], msg["counterparty"], msg["amount"],
                 "final" if is_late else "pending", int(is_late)))
            if cur.rowcount == 0:
                self.outcomes["duplicate_ignored"] += 1
            else:
                self.outcomes["inserted"] += 1
                self.outcomes["late_backfilled"] += int(is_late)

    def supply(self, finalized_only: bool = False) -> dict[str, int]:
        where = "status='final'" if finalized_only else "status!='orphaned'"
        rows = self.db.execute(
            f"SELECT chain, SUM(CASE kind WHEN 'burn' THEN -amount WHEN 'transfer' THEN 0 ELSE amount END) "
            f"FROM events WHERE {where} GROUP BY chain").fetchall()
        return dict(rows)

    def holders(self, chain: str | None = None) -> list[dict]:
        q = f"SELECT chain, account, SUM(d) b FROM ({DELTAS}) WHERE status!='orphaned' GROUP BY chain, account HAVING b!=0"
        rows = self.db.execute(q).fetchall()
        return [{"chain": c, "account": a, "balance": b} for c, a, b in sorted(rows) if chain in (None, c)]

    def yield_by_chain(self) -> dict[str, int]:
        rows = self.db.execute(
            "SELECT chain, SUM(amount) FROM events WHERE kind='yield' AND status!='orphaned' GROUP BY chain")
        return dict(rows.fetchall())

    def restated(self) -> dict[str, int]:
        return dict(self.db.execute("SELECT chain, COUNT(*) FROM events WHERE late=1 GROUP BY chain").fetchall())


def naive_supply(feed: Feed) -> dict[str, int]:
    out = {c: 0 for c in FINALITY}
    for m in feed.messages:
        if m["type"] == "event" and m["kind"] != "transfer":
            out[m["chain"]] += -m["amount"] if m["kind"] == "burn" else m["amount"]
    return out


def reconcile(ledger: Ledger, feed: Feed) -> list[dict]:
    naive = naive_supply(feed)
    modeled = ledger.supply()
    rows = []
    for chain in FINALITY:
        m = modeled.get(chain, 0)
        rows.append({"chain": chain, "onchain": feed.truth_supply[chain], "modeled": m,
                     "diff": m - feed.truth_supply[chain], "ok": m == feed.truth_supply[chain],
                     "naive": naive[chain], "naive_diff": naive[chain] - feed.truth_supply[chain]})
    return rows


def quality_tests(ledger: Ledger, feed: Feed) -> list[dict]:
    holders = ledger.holders()
    supply = ledger.supply()
    per_chain = {c: sum(h["balance"] for h in holders if h["chain"] == c) for c in FINALITY}
    truth = {(c, a): v for c, hs in feed.truth_holders.items() for a, v in hs.items()}
    got = {(h["chain"], h["account"]): h["balance"] for h in holders}
    return [
        {"name": "no negative balances", "ok": all(h["balance"] >= 0 for h in holders)},
        {"name": "holder balances sum to supply on every chain", "ok": per_chain == {c: supply.get(c, 0) for c in FINALITY}},
        {"name": "every holder balance matches onchain state", "ok": got == truth},
        {"name": "one row per event id (replays absorbed)", "ok": ledger.db.execute(
            "SELECT COUNT(*) = COUNT(DISTINCT id) FROM events").fetchone()[0] == 1
            and ledger.outcomes["inserted"] + ledger.outcomes["duplicate_ignored"] == sum(
                1 for m in feed.messages if m["type"] == "event")},
    ]


def freshness(ledger: Ledger) -> list[dict]:
    out = []
    for chain in FINALITY:
        head = ledger.head(chain)
        lag = TIP_LAG[chain]
        out.append({"chain": chain, "ingested_head": head, "lag_blocks": lag, "target_blocks": FRESHNESS_TARGET,
                    "ok": lag <= FRESHNESS_TARGET})
    return out
