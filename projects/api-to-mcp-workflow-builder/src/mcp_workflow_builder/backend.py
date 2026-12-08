"""In-memory stand-in for the customer's REST API: tenant-scoped records, scope-checked calls."""
from __future__ import annotations

from typing import Any

from .data import SCOPES, seed


class ApiError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status
        self.message = message


class Backend:
    def __init__(self) -> None:
        self.db = seed()
        self._n = 0

    def _own(self, kind: str, key: str, tenant: str) -> dict[str, Any]:
        rec = self.db[kind].get(key)
        if rec is None or rec["tenant"] != tenant:
            raise ApiError(404, f"{kind[:-1]} {key} not found")
        return rec

    def call(self, op: str, args: dict[str, Any], tenant: str, scopes: list[str], *,
             dry_run: bool = False) -> dict[str, Any]:
        need = SCOPES[op]
        if need not in scopes:
            raise ApiError(403, f"missing scope {need}")
        return getattr(self, "_" + op)(args, tenant, dry_run)

    def _list_orders(self, a: dict, tenant: str, dry: bool) -> dict:
        rows = [o for o in self.db["orders"].values() if o["tenant"] == tenant
                and a.get("status", o["status"]) == o["status"]
                and a.get("customer_id", o["customer_id"]) == o["customer_id"]]
        return {"orders": [_public(o) for o in rows], "count": len(rows)}

    def _get_order(self, a: dict, tenant: str, dry: bool) -> dict:
        return _public(self._own("orders", a["order_id"], tenant))

    def _get_customer(self, a: dict, tenant: str, dry: bool) -> dict:
        return _public(self._own("customers", a["customer_id"], tenant))

    def _next(self, prefix: str) -> str:
        self._n += 1
        return f"{prefix}-{self._n:03d}"

    def _create_ticket(self, a: dict, tenant: str, dry: bool) -> dict:
        self._own("orders", a["order_id"], tenant)
        t = {"id": "T-DRY" if dry else self._next("T"), "order_id": a["order_id"], "title": a["title"],
             "priority": a.get("priority", "low"), "status": "open"}
        if not dry:
            self.db["tickets"][t["id"]] = {**t, "tenant": tenant}
        return t

    def _expedite_order(self, a: dict, tenant: str, dry: bool) -> dict:
        o = self._own("orders", a["order_id"], tenant)
        if not dry:
            o["lane"] = "priority"
        return {"order_id": o["id"], "lane": "priority", "reason": a["reason"]}

    def _send_notification(self, a: dict, tenant: str, dry: bool) -> dict:
        n = {"id": "N-DRY" if dry else self._next("N"), "to": a["to"], "subject": a["subject"],
             "sent": not dry}
        if not dry:
            self.db["notifications"].append({**n, "body": a["body"]})
        return n


def _public(rec: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in rec.items() if k != "tenant"}
