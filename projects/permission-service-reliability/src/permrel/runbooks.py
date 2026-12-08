"""Runbook index. Sections are retrieved with BM25; each recommendation cites the section it came from."""

from __future__ import annotations

import math
import re
from collections import Counter
from typing import Any

RUNBOOKS: list[dict[str, Any]] = [
    {"id": "RB-01", "title": "Latency regression after a rollout", "action": "rollback_deploy",
     "text": "check latency p99 rose right after a deploy rollout; dispatch cache cold or hit ratio dropped. "
             "Compare the deploy time with the onset of the breach. Roll back the service to the previous version in the "
             "affected regions, then watch p99 and cache hit ratio recover before resuming the rollout."},
    {"id": "RB-02", "title": "Capacity saturation: traffic surge", "action": "scale_capacity",
     "text": "request rate far above baseline, cpu high, datastore connection pool exhausted, deadline exceeded errors. "
             "Add replicas within the datastore connection budget and raise the pool; rate limit the heavy tenant."},
    {"id": "RB-03", "title": "Rate limit one tenant", "action": "ratelimit_tenant",
     "text": "single tenant driving a traffic surge and saturation; apply a per tenant rate limit so other tenants keep "
             "their latency while capacity is added."},
    {"id": "RB-04", "title": "Datastore node or range unavailable", "action": "failover_datastore",
     "text": "errors unavailable from the datastore, node down, range lost quorum, datastore query latency high while "
             "traffic is flat and cpu is low. Cordon the unreachable node, confirm quorum remains, serve from healthy "
             "replicas; do not add connections to a degraded datastore."},
    {"id": "RB-05", "title": "Configuration drift in one region", "action": "reapply_config",
     "text": "one region differs from the others; live configuration differs from git, a configmap was edited by hand, "
             "dispatch cache disabled. Reapply the declared configuration from git and restart the pods in that region."},
    {"id": "RB-06", "title": "Watch lag alert during bulk writes", "action": "tune_alert",
     "text": "watch revision lag alert while user facing latency and errors are healthy; a bulk import job wrote millions "
             "of relationships and the lag cleared by itself. Tune the alert threshold and duration, do not page."},
    {"id": "RB-07", "title": "Synthetic probe failing, customers healthy", "action": None,
     "text": "canary check probe failing but real check latency and error rate are healthy; probe credential expired, "
             "unauthenticated 401 from the canary principal. No production change: resolve the alert and ask the "
             "monitoring owner to refresh the probe token."},
    {"id": "RB-08", "title": "Error budget and burn rate", "action": None,
     "text": "multi window burn rate: page at 14.4x over one hour and five minutes, ticket at 6x over six hours; budget "
             "for a 99.95 percent availability objective over 30 days is 21.6 minutes."},
    {"id": "RB-09", "title": "Consistency and revision lag", "action": None,
     "text": "at least as fresh as token, minimize latency versus fully consistent reads; quantization window of revisions; "
             "stale reads are bounded by the revision lag and are not an outage unless the objective is breached."},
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
                scored.append({"id": d["id"], "title": d["title"], "action": d["action"], "score": round(s, 2),
                               "text": d["text"]})
        return sorted(scored, key=lambda x: -x["score"])[:k]


INDEX = Index(RUNBOOKS)
