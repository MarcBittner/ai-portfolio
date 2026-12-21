"""Search index over accepted records, standing in for a search cluster. Writes are idempotent on (domain, ip, seen_at) so a replayed batch adds nothing."""

from __future__ import annotations

from collections import defaultdict


class Index:
    def __init__(self) -> None:
        self.docs: dict[tuple, dict] = {}
        self.by_domain: dict[str, set[tuple]] = defaultdict(set)
        self.by_ip: dict[str, set[tuple]] = defaultdict(set)
        self.writes = 0
        self.duplicate_writes = 0

    def put(self, rec: dict) -> bool:
        self.writes += 1
        key = (rec["domain"], rec["ip"], rec["seen_at"])
        if key in self.docs:
            self.duplicate_writes += 1
            return False
        self.docs[key] = rec
        self.by_domain[rec["domain"]].add(key)
        self.by_ip[rec["ip"]].add(key)
        return True

    def search(self, q: str, limit: int = 25) -> dict:
        q = q.strip().lower()
        if not q:
            return {"query": q, "hits": [], "pivot": []}
        if q in self.by_ip:
            keys = self.by_ip[q]
            hits = sorted((self.docs[k] for k in keys), key=lambda r: r["seen_at"], reverse=True)
            return {"query": q, "kind": "ip", "total": len(hits), "hits": hits[:limit], "pivot": sorted({h["domain"] for h in hits})[:limit]}
        keys = {k for d, ks in self.by_domain.items() if q in d for k in ks}
        hits = sorted((self.docs[k] for k in keys), key=lambda r: r["seen_at"], reverse=True)
        ips = {h["ip"] for h in hits}
        pivot = sorted({self.docs[k]["domain"] for ip in ips for k in self.by_ip[ip]} - {h["domain"] for h in hits})
        return {"query": q, "kind": "domain", "total": len(hits), "hits": hits[:limit], "pivot": pivot[:limit]}

    def stats(self) -> dict:
        return {"documents": len(self.docs), "domains": len(self.by_domain), "addresses": len(self.by_ip), "writes": self.writes, "duplicate_writes": self.duplicate_writes}
