"""Runbook index. Sections are retrieved with BM25; each recommendation cites the section it came from."""

from __future__ import annotations

import math
import re
from collections import Counter
from typing import Any

RUNBOOKS: list[dict[str, Any]] = [
    {"id": "RB-01", "title": "Slow spin-up after an image release", "action": "rollback_image",
     "text": "range spin-up time rose right after a golden image release; warm pool miss, first boot patching, cold base "
             "image. Compare the release time with the onset of the breach. Pin the range pool to the previous image in the "
             "affected clouds, then watch spin-up time and warm pool hit ratio recover before resuming the release."},
    {"id": "RB-02", "title": "Quota exhaustion: exercise start burst", "action": "raise_quota",
     "text": "range build requests far above baseline, vCPU quota nearly used, VcpuLimitExceeded errors, builds failing "
             "to place VMs. File a quota increase within the account cap; provider approval can take hours, so also "
             "stagger the exercise cohort."},
    {"id": "RB-03", "title": "Stagger one exercise cohort", "action": "stagger_cohort",
     "text": "single exercise cohort requesting dozens of ranges at once and exhausting quota; launch in waves of eight "
             "ranges so other exercises keep building while quota is added."},
    {"id": "RB-04", "title": "Provider zone capacity or API failure", "action": "failover_zone",
     "text": "errors from the cloud api, InsufficientInstanceCapacity, zone placement failing, provisioning api latency high "
             "while build requests are flat and workers are idle. Stop placing new ranges in the failing zone, confirm "
             "two zones remain, build in healthy zones; do not retry harder against a degraded provider."},
    {"id": "RB-05", "title": "Declared versus running drift in one cloud", "action": "reapply_terraform",
     "text": "one cloud differs from the others; live launch template differs from Terraform in git, console edit, warm pool "
             "size zero. Reapply the declared Terraform for that cloud and refill the warm pool."},
    {"id": "RB-06", "title": "Teardown backlog alert after an exercise", "action": "tune_alert",
     "text": "expired ranges not torn down alert while spin-up and build success are healthy; a scheduled exercise ended and "
             "the teardown queue drained by itself. Tune the alert threshold and duration, do not page."},
    {"id": "RB-07", "title": "Synthetic canary range failing, trainee ranges healthy", "action": None,
     "text": "canary range probe failing but real range builds are healthy; service account key expired, unauthenticated 401 "
             "from the canary principal. No production change: resolve the alert and ask the owner to rotate the key "
             "through workload identity federation."},
    {"id": "RB-08", "title": "Error budget and burn rate", "action": None,
     "text": "multi window burn rate: page at 14.4x over one hour and five minutes, ticket at 6x over six hours; budget "
             "for a 99.5 percent range build success objective over 30 days is 216 minutes."},
    {"id": "RB-09", "title": "Idle and expired range cleanup", "action": None,
     "text": "ranges past their lease are deleted by the teardown queue within a delete budget per minute; orphans cost "
             "money until deleted and are not an outage unless teardown stalls for more than an hour."},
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
