"""Runbook index. Sections are retrieved with BM25; each recommendation cites the section it came from."""

from __future__ import annotations

import math
import re
from collections import Counter
from typing import Any

RUNBOOKS: list[dict[str, Any]] = [
    {"id": "RB-01", "title": "Identity provider outage",
     "text": "customer identity provider timeouts, sso login failing, upstream idp errors; password login unaffected. "
             "Extend the session revalidation grace so existing sessions keep refreshing, enable magic link break glass "
             "for the affected tenants, post a status update naming the provider. Do not fail over other tenants."},
    {"id": "RB-02", "title": "Signing key rotation went wrong",
     "text": "unknown kid errors, token verification failing right after a key rotation, jwks cache stale. Publish the new "
             "key one cache ttl before signing with it; shorten the jwks cache ttl if a rotation is in flight; never "
             "remove the old key until tokens signed with it have expired."},
    {"id": "RB-03", "title": "Rate limit storm from one tenant",
     "text": "429 responses across all tenants, one tenant sending most of the traffic, shared rate limiter redis "
             "saturated. Key the limiter per tenant and shed the noisy tenant; as a last resort let the limiter fail "
             "open on cheap read paths such as token verification and permission checks."},
    {"id": "RB-04", "title": "Session store failover",
     "text": "session store redis connection errors, session refresh and login failing together, primary lost. Promote "
             "the replica automatically; allow signed refresh tokens while the store is down and accept that revocation "
             "is delayed."},
    {"id": "RB-05", "title": "Primary database failover",
     "text": "database primary connection errors, failover event, writes failing, logins and directory sync failing "
             "while reads from the replica work. Put a connection proxy in front so clients reconnect fast; raise the "
             "permission check cache ttl so reads do not depend on the primary."},
    {"id": "RB-06", "title": "Synthetic probe failing, customers healthy",
     "text": "single canary probe failing while customer error rate and login success are healthy; probe credential or "
             "one probe region flapping. No production change: resolve the alert and ask the monitoring owner to fix the "
             "probe."},
    {"id": "RB-07", "title": "Customer status update",
     "text": "draft a status page update after any customer visible incident: affected product area, start time, what "
             "we know, next update time. Never name a customer."},
    {"id": "RB-08", "title": "Error budget policy",
     "text": "availability objective 99.99 percent over 30 days leaves 4.3 minutes of budget; page when a single "
             "incident burns a quarter of it; freeze risky rollouts when the budget is spent."},
]
_TOK = re.compile(r"[a-z0-9]+")


def tokens(s: str) -> list[str]:
    return _TOK.findall(s.lower())


class Index:
    def __init__(self, docs: list[dict[str, Any]], k1: float = 1.5, b: float = 0.75):
        self.docs, self.k1, self.b = docs, k1, b
        self.tf = [Counter(tokens(d["title"] + " " + d["text"])) for d in docs]
        self.len = [sum(c.values()) for c in self.tf]
        self.avg = sum(self.len) / len(docs)
        df = Counter(t for c in self.tf for t in c)
        n = len(docs)
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}

    def search(self, query: str, k: int = 3) -> list[dict[str, Any]]:
        q = tokens(query)
        scored = []
        for d, tf, ln in zip(self.docs, self.tf, self.len, strict=True):
            s = sum(self.idf.get(t, 0) * tf[t] * (self.k1 + 1) / (tf[t] + self.k1 * (1 - self.b + self.b * ln / self.avg))
                    for t in q if t in tf)
            if s > 0:
                scored.append({"id": d["id"], "title": d["title"], "score": round(s, 2),
                               "text": d["text"]})
        return sorted(scored, key=lambda x: -x["score"])[:k]


INDEX = Index(RUNBOOKS)
