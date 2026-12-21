"""Serving store standing in for a search cluster. Writes are idempotent on (tenant, supplier, site, part, date) so a replayed batch adds nothing. Every read is scoped to one tenant."""

from __future__ import annotations

from collections import defaultdict

from supplieringest.validate import key_of


class Index:
    def __init__(self) -> None:
        self.docs: dict[tuple, dict] = {}
        self.writes = 0
        self.duplicate_writes = 0

    def put(self, rec: dict) -> bool:
        self.writes += 1
        k = key_of(rec)
        if k in self.docs:
            self.duplicate_writes += 1
            return False
        self.docs[k] = rec
        return True

    def keys(self) -> set[tuple]:
        return set(self.docs)

    def search(self, tenant: str, q: str, limit: int = 25) -> dict:
        q = q.strip().lower()
        mine = [r for r in self.docs.values() if r["tenant"] == tenant]
        if not q:
            return {"query": q, "tenant": tenant, "hits": [], "pivot": []}
        if q.upper() in {r["part"] for r in mine}:
            hits = sorted((r for r in mine if r["part"] == q.upper()), key=lambda r: r["reported_at"], reverse=True)
            suppliers = sorted({h["supplier"] for h in hits})
            return {"query": q, "tenant": tenant, "kind": "part", "total": len(hits), "hits": hits[:limit], "pivot": suppliers[:limit], "single_source": len(suppliers) == 1}
        hits = sorted((r for r in mine if q in r["supplier"]), key=lambda r: r["reported_at"], reverse=True)
        parts = {h["part"] for h in hits}
        pivot = sorted({r["supplier"] for r in mine if r["part"] in parts} - {h["supplier"] for h in hits})
        return {"query": q, "tenant": tenant, "kind": "supplier", "total": len(hits), "hits": hits[:limit], "pivot": pivot[:limit]}

    def stats(self) -> dict:
        per: dict[str, int] = defaultdict(int)
        for r in self.docs.values():
            per[r["tenant"]] += 1
        return {"documents": len(self.docs), "tenants": dict(per), "writes": self.writes, "duplicate_writes": self.duplicate_writes}
