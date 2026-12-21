from __future__ import annotations

from . import feed as feedmod
from .ledger import Ledger, freshness, quality_tests, reconcile

FIELDS = {
    "v1": {"supply": ["chain", "supply", "finalized_supply", "decimals"],
           "holders": ["chain", "account", "balance"], "yield": ["chain", "yield_accrued"]},
    "v2": {"supply": ["chain", "supply", "finalized_supply", "decimals", "late_restated_events", "as_of_head"]},
}


class State:
    def __init__(self) -> None:
        self.ledger = Ledger()
        self.feed = feedmod.build()
        self.summary: dict = {}
        self.run()

    def run(self, replays: bool = True, reorgs: bool = True, late: bool = True) -> dict:
        ledger = Ledger()
        feed = feedmod.build(replays, reorgs, late)
        for msg in feed.messages:
            ledger.ingest(msg)
        ledger.db.commit()
        self.ledger, self.feed = ledger, feed
        rec = reconcile(ledger, feed)
        tests = quality_tests(ledger, feed)
        fresh = freshness(ledger)
        self.summary = {
            "flags": {"replays": replays, "reorgs": reorgs, "late": late},
            "messages": len(feed.messages), "injected": feed.injected, "outcomes": ledger.outcomes,
            "reconciliation": rec, "tests": tests, "freshness": fresh,
            "alerts": [f"{f['chain']}: {f['lag_blocks']} blocks behind tip, target {f['target_blocks']}"
                       for f in fresh if not f["ok"]]
                      + [f"{r['chain']}: modeled supply off onchain by {r['diff']}" for r in rec if not r["ok"]]
                      + [f"test failed: {t['name']}" for t in tests if not t["ok"]],
        }
        return self.summary

    def supply_v1(self) -> list[dict]:
        sup, fin = self.ledger.supply(), self.ledger.supply(True)
        return [{"chain": c, "supply": sup.get(c, 0), "finalized_supply": fin.get(c, 0), "decimals": 6}
                for c in feedmod.FINALITY]

    def supply_v2(self) -> list[dict]:
        late = self.ledger.restated()
        return [{**row, "late_restated_events": late.get(row["chain"], 0),
                 "as_of_head": self.ledger.head(row["chain"])} for row in self.supply_v1()]

    def yield_v1(self) -> list[dict]:
        y = self.ledger.yield_by_chain()
        return [{"chain": c, "yield_accrued": y.get(c, 0)} for c in feedmod.FINALITY]
