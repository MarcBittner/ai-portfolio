"""The reconciliation check: card network transactions against ledger entries. All rows are synthetic."""

from __future__ import annotations

import random

from .sim import NOW, Scenario, clock

GRACE_MIN = 15
PER_MIN = 4
MERCHANTS = ("Harbor Air", "Pine Hotel", "Metro Cab", "Cloudline Software", "Corner Deli", "Atlas Office Supply")


def sample(sc: Scenario, repaired: bool = False) -> tuple[list[dict], list[dict]]:
    """One hour of transactions and the ledger rows that exist for them."""
    rng = random.Random(f"recon:{sc.key}:{sc.seed}")
    txns, ledger = [], []
    for n in range(60 * PER_MIN):
        minute = NOW - 60 + n // PER_MIN
        txn = {"id": f"txn_{sc.seed}{n:04d}", "minute": minute, "cents": rng.randint(450, 90000), "merchant": rng.choice(MERCHANTS)}
        txns.append(txn)
        during = minute >= sc.onset
        if sc.truth == "matcher_stalled" and during and not repaired:
            continue
        cents = txn["cents"]
        if sc.truth == "unknown" and during and rng.random() < 0.12:
            cents += rng.choice((-1, 1)) * rng.randint(100, 900)
        ledger.append({"txn_id": txn["id"], "cents": cents})
    return txns, ledger


def check(txns: list[dict], ledger: list[dict], now: int = NOW) -> dict:
    posted: dict[str, list[int]] = {}
    for row in ledger:
        posted.setdefault(row["txn_id"], []).append(row["cents"])
    matched = waiting = 0
    exceptions = []
    for t in txns:
        rows = posted.get(t["id"], [])
        if len(rows) == 1 and rows[0] == t["cents"]:
            matched += 1
            continue
        if not rows and now - t["minute"] <= GRACE_MIN:
            waiting += 1
            continue
        kind = "not in ledger" if not rows else "posted twice" if len(rows) > 1 else "amount differs"
        exceptions.append({"id": t["id"], "time": clock(t["minute"]), "merchant": t["merchant"], "kind": kind,
                           "card_cents": t["cents"], "ledger_cents": rows[0] if rows else None})
    return {"checked": len(txns), "matched": matched, "waiting": waiting, "exceptions": len(exceptions),
            "by_kind": {k: sum(e["kind"] == k for e in exceptions) for k in ("not in ledger", "amount differs", "posted twice")},
            "oldest": exceptions[:6], "grace_min": GRACE_MIN}
