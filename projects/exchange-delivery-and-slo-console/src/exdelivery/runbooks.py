"""Runbook sections and a small BM25 retriever."""

from __future__ import annotations

import math
import re
from collections import Counter

RUNBOOKS: dict[str, dict] = {
    "rb-deploy-rollback": {"title": "Roll back a bad release", "sections": {
        "symptoms": "Order latency and error rate rise within minutes of a deploy. The newest version is slower than the previous version on the same traffic. CPU is not saturated.",
        "steps": "Confirm the latency split between versions. Roll back the deploy to the previous version through the pipeline. Verify p99 and errors return to baseline within ten minutes. Keep the failed build for analysis.",
        "followups": "Add a canary stage with an automatic SLO gate to the pipeline. Require a latency regression test on the order book rebuild path. Record rollback time in the release log.",
    }},
    "rb-edge-saturation": {"title": "WebSocket edge and matching saturation", "sections": {
        "symptoms": "Connection use above ninety percent, CPU high, consumer lag growing, new sessions refused during a high-volume sports event. Latency rises with load, not with a release.",
        "steps": "Scale out the edge and matching replicas ahead of the load. Shed non-essential market data subscriptions. Check autoscaler headroom and node capacity. Verify connection use falls below seventy percent.",
        "followups": "Run a capacity test before each high-volume event. Pre-scale on the event calendar. Alert on connection use and consumer lag before latency moves.",
    }},
    "rb-dependency-failover": {"title": "Settlement gateway dependency failure", "sections": {
        "symptoms": "Upstream timeouts to the settlement gateway, dependency error rate above ten percent, dependency latency in seconds. Our CPU and deploy history are normal.",
        "steps": "Open the circuit breaker for the gateway and fail over to the secondary settlement route. Queue settlement requests for replay. Contact the provider with the timeout timeline. Verify errors fall below one percent.",
        "followups": "Add a circuit breaker with a timeout budget on every external call. Test the secondary route monthly. Alert on dependency error rate separately from our own errors.",
    }},
    "rb-config-drift": {"title": "Drift between Terraform and the cluster", "sections": {
        "symptoms": "A manual cluster change altered autoscaler limits. The Terraform plan shows a diff on max_replicas. Replicas are stuck at a cap below demand and CPU is high.",
        "steps": "Review the Terraform plan diff. Re-apply the desired state through the pipeline with approval. Confirm replicas follow demand again. Record who approved the apply in the audit log.",
        "followups": "Restrict kubectl write access in production. Run a scheduled drift check that pages on scaling attributes. Move the emergency change path into a reviewed workflow.",
    }},
    "rb-alert-tuning": {"title": "Noisy latency alerts", "sections": {
        "symptoms": "The same latency alert fires many times a day while the SLO is met. Single-minute spikes cross a tight threshold. Error rate is normal.",
        "steps": "Replace the static threshold with a multi-window burn-rate alert tied to the latency SLO. Keep a page only for fast burn. Route slow burn to a ticket. Verify the alert would not have fired on the last week of spikes.",
        "followups": "Review every alert against its SLO quarterly. Delete alerts that nobody acts on. Track pages per on-call shift.",
    }},
    "rb-probe-maintenance": {"title": "Probe failure during planned maintenance", "sections": {
        "symptoms": "A synthetic probe fails for a few minutes while a planned maintenance window covers the same service. Real order latency and errors are normal. The alert fired once.",
        "steps": "Check the maintenance calendar for the window. Confirm real traffic metrics are unaffected. Take no action and let the alert resolve. Note the probe suppression gap.",
        "followups": "Suppress probe alerts automatically inside announced maintenance windows. Link the change record to the calendar entry.",
    }},
    "rb-kafka-lag": {"title": "Consumer lag on order events", "sections": {
        "symptoms": "Kafka consumer lag grows on the order events topic, partitions uneven, consumers restarting.",
        "steps": "Check partition skew and consumer group membership. Add consumers up to the partition count. Pause non-critical consumers.",
        "followups": "Alert on lag growth rate. Review partition count against peak throughput.",
    }},
    "rb-canary-gates": {"title": "Canary and blue/green gate policy", "sections": {
        "symptoms": "Release strategy question: how much traffic, how long to bake, which gates decide.",
        "steps": "Stages one, five, twenty-five, fifty, one hundred percent. Gates on p99 against the previous version and an absolute ceiling, error rate delta, and a minimum sample count. Any breach rolls back automatically.",
        "followups": "Review gate thresholds after every incident that a gate would have caught.",
    }},
}

_TOKEN = re.compile(r"[a-z0-9_]+")


def _tok(text: str) -> list[str]:
    return _TOKEN.findall(text.lower())


class Index:
    def __init__(self) -> None:
        self.chunks: list[tuple[str, str]] = []
        self.tokens: list[Counter] = []
        for doc, rb in RUNBOOKS.items():
            for sec, text in rb["sections"].items():
                self.chunks.append((doc, sec))
                self.tokens.append(Counter(_tok(f"{rb['title']} {text}")))
        self.n = len(self.chunks)
        self.avg = sum(sum(c.values()) for c in self.tokens) / self.n
        self.df = Counter(t for c in self.tokens for t in c)

    def search(self, query: str, k: int = 3) -> list[dict]:
        q = _tok(query)
        out = []
        for (doc, sec), tf in zip(self.chunks, self.tokens, strict=True):
            dl = sum(tf.values())
            score = 0.0
            for t in set(q):
                if t not in tf:
                    continue
                idf = math.log(1 + (self.n - self.df[t] + 0.5) / (self.df[t] + 0.5))
                score += idf * tf[t] * 2.5 / (tf[t] + 1.5 * (0.25 + 0.75 * dl / self.avg))
            if score > 0:
                out.append({"doc": doc, "section": sec, "title": RUNBOOKS[doc]["title"], "text": RUNBOOKS[doc]["sections"][sec], "score": round(score, 3)})
        return sorted(out, key=lambda r: -r["score"])[:k]


INDEX = Index()
