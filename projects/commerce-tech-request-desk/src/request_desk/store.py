from __future__ import annotations

import sqlite3
import threading
from typing import Any

from .scoring import route, score

SCHEMA = """
CREATE TABLE requests (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  title TEXT NOT NULL, area TEXT NOT NULL, requester TEXT NOT NULL, kind TEXT NOT NULL,
  revenue_at_risk_month INTEGER NOT NULL, savings_month INTEGER NOT NULL,
  customers_affected INTEGER NOT NULL, effort_days INTEGER NOT NULL,
  compliance INTEGER NOT NULL, outage_risk INTEGER NOT NULL, repeatable INTEGER NOT NULL,
  human_judgment TEXT NOT NULL, score REAL NOT NULL, route TEXT NOT NULL, why TEXT NOT NULL,
  reasons TEXT NOT NULL
)"""

SEED: list[dict[str, Any]] = [
    dict(title="Checkout fails for saved cards on mobile Safari", area="storefront", requester="E-Commerce", kind="bug", revenue_at_risk_month=42000, savings_month=0, customers_affected=900, effort_days=4, compliance=False, outage_risk=True, repeatable=False, human_judgment="low"),
    dict(title="Subscription skip and swap self-service", area="subscriptions", requester="Customer Care", kind="feature", revenue_at_risk_month=18000, savings_month=6000, customers_affected=3000, effort_days=15, compliance=False, outage_risk=False, repeatable=False, human_judgment="low"),
    dict(title="Delete-my-data request workflow (privacy law)", area="customer-service", requester="Legal", kind="feature", revenue_at_risk_month=0, savings_month=0, customers_affected=200, effort_days=12, compliance=True, outage_risk=False, repeatable=False, human_judgment="low"),
    dict(title="Auto-tag and draft replies for order-status tickets", area="customer-service", requester="Customer Care", kind="feature", revenue_at_risk_month=0, savings_month=9000, customers_affected=0, effort_days=8, compliance=False, outage_risk=False, repeatable=True, human_judgment="low"),
    dict(title="Warehouse pick-list sync drops orders over 500 a day", area="fulfillment", requester="Operations", kind="bug", revenue_at_risk_month=30000, savings_month=4000, customers_affected=400, effort_days=6, compliance=False, outage_risk=True, repeatable=False, human_judgment="low"),
    dict(title="Daily order to ledger reconciliation report", area="finance", requester="Finance", kind="feature", revenue_at_risk_month=0, savings_month=5000, customers_affected=0, effort_days=5, compliance=False, outage_risk=False, repeatable=True, human_judgment="low"),
    dict(title="Replace the custom loyalty module", area="storefront", requester="E-Commerce", kind="feature", revenue_at_risk_month=8000, savings_month=2000, customers_affected=5000, effort_days=45, compliance=False, outage_risk=False, repeatable=True, human_judgment="medium"),
    dict(title="Quarterly restore test of the order database", area="it-security", requester="CTO", kind="feature", revenue_at_risk_month=0, savings_month=0, customers_affected=0, effort_days=3, compliance=False, outage_risk=True, repeatable=False, human_judgment="low"),
    dict(title="Supplier quality-score dashboard for buyers", area="fulfillment", requester="Sourcing", kind="feature", revenue_at_risk_month=0, savings_month=1500, customers_affected=0, effort_days=20, compliance=False, outage_risk=False, repeatable=False, human_judgment="high"),
    dict(title="Where do I find last quarter's shipping SLA numbers?", area="finance", requester="Finance", kind="question", revenue_at_risk_month=0, savings_month=0, customers_affected=0, effort_days=1, compliance=False, outage_risk=False, repeatable=False, human_judgment="low"),
    dict(title="Homepage banner A/B test hook", area="storefront", requester="E-Commerce", kind="feature", revenue_at_risk_month=12000, savings_month=0, customers_affected=0, effort_days=5, compliance=False, outage_risk=False, repeatable=False, human_judgment="low"),
    dict(title="Retire the old PHP gift-card endpoint", area="it-security", requester="CTO", kind="feature", revenue_at_risk_month=0, savings_month=800, customers_affected=60, effort_days=10, compliance=True, outage_risk=False, repeatable=False, human_judgment="low"),
]

KINDS = ("bug", "feature", "question")
JUDGMENT = ("low", "medium", "high")


class Store:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.reset()

    def reset(self) -> None:
        with getattr(self, "_lock", threading.Lock()):
            self.db = sqlite3.connect(":memory:", check_same_thread=False)
            self.db.row_factory = sqlite3.Row
            self.db.execute(SCHEMA)
        for r in SEED:
            self.add(r)

    def add(self, r: dict[str, Any]) -> dict[str, Any]:
        s, d = score(r), route(r)
        with self._lock:
            cur = self.db.execute(
                "INSERT INTO requests (title, area, requester, kind, revenue_at_risk_month, savings_month,"
                " customers_affected, effort_days, compliance, outage_risk, repeatable, human_judgment,"
                " score, route, why, reasons) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (r["title"], r["area"], r["requester"], r["kind"], r["revenue_at_risk_month"],
                 r["savings_month"], r["customers_affected"], r["effort_days"], int(r["compliance"]),
                 int(r["outage_risk"]), int(r["repeatable"]), r["human_judgment"], s["score"],
                 d["route"], d["why"], "; ".join(s["reasons"])),
            )
            self.db.commit()
            rid = cur.lastrowid
        return self.get(rid)  # type: ignore[arg-type,return-value]

    def get(self, rid: int) -> dict[str, Any] | None:
        with self._lock:
            row = self.db.execute("SELECT * FROM requests WHERE id=?", (rid,)).fetchone()
        return self._out(row) if row else None

    def all(self) -> list[dict[str, Any]]:
        with self._lock:
            rows = self.db.execute("SELECT * FROM requests ORDER BY score DESC, id").fetchall()
        return [self._out(r) for r in rows]

    @staticmethod
    def _out(row: sqlite3.Row) -> dict[str, Any]:
        d = dict(row)
        for k in ("compliance", "outage_risk", "repeatable"):
            d[k] = bool(d[k])
        d["reasons"] = d["reasons"].split("; ")
        return d
