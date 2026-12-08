"""Runbook index: BM25 over runbook sections, so every recommendation cites a section."""

from __future__ import annotations

import math
import re

RUNBOOKS: dict[str, dict[str, str]] = {
    "gateway-rollout": {
        "Symptoms": "route registration rejected invalid upstream spec after gateway rollout; 5xx on register_route; success rate drops right after deploy",
        "Mitigation": "roll back the gateway deployment to the previous version, then confirm route registration succeeds and the provisioning success rate recovers.",
        "Follow-up": "add the rejected spec to the pre-deploy route validation suite; require a canary stage for gateway config changes",
    },
    "node-pool-capacity": {
        "Symptoms": "FailedScheduling insufficient cpu; pods pending; node pool at max size; provisioning latency p95 climbs; create_namespace slow",
        "Mitigation": "raise the node pool max size by two nodes and let the autoscaler add capacity. Check pending pods drain. Do not restart workflows until pods schedule.",
        "Follow-up": "review per-tenant resource requests; set a capacity alert at 80 percent cpu on the provisioning pool",
    },
    "analytics-store-outage": {
        "Symptoms": "clickhouse connection refused; replica heartbeat lost; init_schema fails; analytics store down; onboarding stalls at schema step",
        "Mitigation": "fail over reads and schema writes to the healthy replica, page the data platform owner, and resume the stalled workflows once init_schema succeeds.",
        "Follow-up": "add replica health to the provisioning pre-flight check",
    },
    "terraform-drift": {
        "Symptoms": "terraform apply 403 permission denied; state drift detected; iam role removed outside Terraform; console change",
        "Mitigation": "run a reconciling terraform apply for the drifted resources so state matches code, after reviewing the plan. Restore the removed role through code, never the console.",
        "Follow-up": "enable drift detection on a schedule; restrict console write access to break-glass roles",
    },
    "alert-hygiene": {
        "Symptoms": "alert fired repeatedly resolved and fired again; flapping alert; latency threshold too tight; success rate within SLO",
        "Mitigation": "no customer impact: widen the alert window and add hysteresis so it fires only when latency stays above threshold for ten minutes. Do not page.",
        "Follow-up": "review alert thresholds against the SLO each quarter",
    },
    "planned-load-test": {
        "Symptoms": "latency spike during scheduled load test; synthetic tenants; spike recovers on its own; annotation says load test",
        "Mitigation": "no action. The spike is the planned test. Silence provisioning alerts during announced test windows and let the metrics recover.",
        "Follow-up": "have the load test tooling create its own alert silence",
    },
}

_TOK = re.compile(r"[a-z0-9_]+")


def _tokens(text: str) -> list[str]:
    return _TOK.findall(text.lower())


class Index:
    def __init__(self) -> None:
        self.docs: list[tuple[str, str, list[str]]] = []
        for doc, secs in RUNBOOKS.items():
            for sec, text in secs.items():
                self.docs.append((doc, sec, _tokens(f"{doc.replace('-', ' ')} {sec} {text}")))
        self.avgdl = sum(len(d[2]) for d in self.docs) / len(self.docs)
        self.df: dict[str, int] = {}
        for _, _, toks in self.docs:
            for w in set(toks):
                self.df[w] = self.df.get(w, 0) + 1

    def search(self, query: str, k: int = 3) -> list[dict]:
        q = _tokens(query)
        n = len(self.docs)
        out = []
        for doc, sec, toks in self.docs:
            score = 0.0
            for w in set(q):
                tf = toks.count(w)
                if not tf:
                    continue
                idf = math.log(1 + (n - self.df[w] + 0.5) / (self.df[w] + 0.5))
                score += idf * tf * 2.2 / (tf + 1.2 * (0.25 + 0.75 * len(toks) / self.avgdl))
            if score > 0:
                out.append({"doc": doc, "section": sec, "score": round(score, 3),
                            "id": f"rb:{doc}#{sec}", "text": RUNBOOKS[doc][sec]})
        out.sort(key=lambda r: -r["score"])
        return out[:k]


INDEX = Index()


def get(doc: str, section: str) -> str | None:
    return RUNBOOKS.get(doc, {}).get(section)
