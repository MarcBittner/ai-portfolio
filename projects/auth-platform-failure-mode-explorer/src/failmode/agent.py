"""Diagnosis agent: read-only tools over the telemetry, one small test per hypothesis, evidence for every
claim, a recommendation that is simulated before it is offered."""

from __future__ import annotations

from typing import Any

from . import failures, sim
from .runbooks import INDEX
from .telemetry import Telemetry, generate

CUSTOMER_IMPACT_PCT = 0.5


class Tools:
    def __init__(self, t: Telemetry):
        self.t = t
        self.evidence: list[dict[str, Any]] = []
        self.a, self.b = t.onset + 1, t.onset + 6
        self.base_a, self.base_b = 2, max(4, t.onset - 4)

    def _add(self, tool: str, query: str, result: str, ok: bool) -> str:
        eid = f"E{len(self.evidence) + 1}"
        self.evidence.append({"id": eid, "tool": tool, "query": query, "result": result, "supports": ok})
        return eid

    def ratio(self, metric: str, factor: float) -> tuple[bool, str]:
        now, base = self.t.window(metric, self.a, self.b), self.t.window(metric, self.base_a, self.base_b)
        ok = now >= factor * max(base, 0.05)
        eid = self._add("metrics", f"avg({metric}[{self.t.clock(self.a)}..{self.t.clock(self.b)}]) >= {factor}x baseline",
                        f"{now:.1f} now vs {base:.1f} baseline", ok)
        return ok, eid

    def drop(self, metric: str, points: float) -> tuple[bool, str]:
        now, base = self.t.window(metric, self.a, self.b), self.t.window(metric, self.base_a, self.base_b)
        ok = base - now >= points
        eid = self._add("metrics", f"avg({metric}) fell by >= {points} points",
                        f"{now:.1f}% now vs {base:.1f}% baseline", ok)
        return ok, eid

    def steady(self, metric: str, points: float) -> tuple[bool, str]:
        now, base = self.t.window(metric, self.a, self.b), self.t.window(metric, self.base_a, self.base_b)
        ok = abs(base - now) < points
        eid = self._add("metrics", f"avg({metric}) within {points} points of baseline",
                        f"{now:.1f}% now vs {base:.1f}% baseline", ok)
        return ok, eid

    def above(self, metric: str, level: float) -> tuple[bool, str]:
        now = self.t.window(metric, self.a, self.b)
        ok = now > level
        eid = self._add("metrics", f"avg({metric}) > {level}", f"{now:.2f}", ok)
        return ok, eid

    def event(self, kind: str, within: int) -> tuple[bool, str]:
        hit = [e for e in self.t.events if e["kind"] == kind and 0 <= self.t.onset - e["at"] <= within]
        res = f"{hit[0]['what']} at {self.t.clock(hit[0]['at'])}" if hit else "none in the window"
        return bool(hit), self._add("events", f"events(kind={kind}) within {within} min before onset", res, bool(hit))

    def logs(self, pattern: str) -> tuple[bool, str]:
        hit = [m for m in self.t.logs if pattern in m["msg"]]
        res = f"{len(hit)} lines, e.g. {hit[0]['msg']!r}" if hit else "0 lines"
        return bool(hit), self._add("logs", f"logs(contains {pattern!r})", res, bool(hit))


HYPOTHESES: dict[str, dict[str, Any]] = {
    "idp_outage": {"title": "A customer identity provider is down",
                   "tests": [("ratio", "idp_upstream_errors", 10), ("drop", "sso_login_success_pct", 20),
                             ("steady", "password_login_success_pct", 1.0)]},
    "key_rotation": {"title": "A signing key rotation outran the JWKS caches",
                     "tests": [("event", "key_rotation", 10), ("ratio", "jwks_unknown_kid", 20),
                               ("logs", "not found in cached JWKS")]},
    "rate_limit_storm": {"title": "One tenant is storming the shared rate limiter",
                         "tests": [("ratio", "ratelimit_429", 10), ("above", "ratelimit_top_tenant_share", 0.6),
                                   ("drop", "token_verify_success_pct", 20)]},
    "session_store_loss": {"title": "The session store lost its primary",
                           "tests": [("ratio", "sessions_conn_errors", 20), ("drop", "session_refresh_success_pct", 20),
                                     ("drop", "password_login_success_pct", 20)]},
    "db_failover": {"title": "The primary database is failing over",
                    "tests": [("ratio", "db_primary_conn_errors", 20), ("event", "db_failover", 5),
                              ("logs", "failover in progress")]},
}


def _run(tools: Tools, test: tuple) -> tuple[bool, str]:
    return getattr(tools, test[0])(*test[1:])


def investigate(key: str, seed: int = 0) -> dict[str, Any]:
    t = generate(key, seed)
    tools = Tools(t)
    steps: list[dict[str, Any]] = []
    impact, eid = tools.above("error_rate_pct", CUSTOMER_IMPACT_PCT)
    steps.append({"step": "Is customer traffic actually failing?", "result": "yes" if impact else "no", "cites": [eid]})
    canary_ok, ceid = tools.above("canary_fail_us_west", 0.5)
    base = {"alert": {**t.alert, "at_clock": t.clock(t.alert["at"])}, "onset": t.clock(t.onset), "steps": steps,
            "seed": seed}
    if not impact:
        steps.append({"step": "Is the alert only a probe?", "result": "yes" if canary_ok else "no", "cites": [ceid]})
        cites = [eid, ceid]
        return {**base, "verdict": "no_action", "root_cause": None, "hypotheses": [], "cites": cites,
                "conclusion": "Customer error rate and login success are healthy; only the synthetic probe is failing. "
                              "No production change.",
                "recommendations": [], "evidence": tools.evidence, "blast": None}
    hyps = []
    for hk, h in HYPOTHESES.items():
        res = [_run(tools, tst) for tst in h["tests"]]
        passed = sum(1 for ok, _ in res if ok)
        hyps.append({"key": hk, "title": h["title"], "passed": passed, "of": len(res),
                     "confirmed": passed == len(res), "cites": [e for _, e in res]})
    confirmed = [h for h in hyps if h["confirmed"]]
    for h in hyps:
        steps.append({"step": f"Test: {h['title']}", "result": f"{h['passed']}/{h['of']} checks passed", "cites": h["cites"]})
    if len(confirmed) != 1:
        return {**base, "verdict": "escalate", "root_cause": None, "hypotheses": hyps, "cites": [eid],
                "conclusion": "No single explanation is confirmed by every check; page the on-call engineer with this evidence.",
                "recommendations": [], "evidence": tools.evidence, "blast": None}
    top = confirmed[0]
    fail = failures.FAILURES[top["key"]]
    blast = sim.simulate(fail)
    recs = recommend(top["key"], blast)
    cites = top["cites"] + [eid]
    return {**base, "verdict": "root_cause", "root_cause": top["key"], "hypotheses": hyps, "cites": cites,
            "conclusion": f"{top['title']}. {fail['summary']} Simulated blast radius: {blast['failed_pct']}% of requests, "
                          f"{blast['tenants_affected']} tenants, {blast['budget_burn_pct']}% of the monthly error budget.",
            "recommendations": recs, "evidence": tools.evidence, "blast": blast}


def recommend(key: str, before: dict[str, Any]) -> list[dict[str, Any]]:
    fail = failures.FAILURES[key]
    recs = []
    for mk in fail["mitigations"]:
        m = failures.MITIGATIONS[mk]
        after = sim.simulate(fail, [m])
        top = INDEX.search(m["runbook_query"], 1)
        recs.append({"action": mk, "title": m["title"], "mutating": m["mutating"], "assumption": m["assumption"],
                     "before_pct": before["failed_pct"], "after_pct": after["failed_pct"],
                     "burn_before_pct": before["budget_burn_pct"], "burn_after_pct": after["budget_burn_pct"],
                     "runbook": {"id": top[0]["id"], "title": top[0]["title"]} if top else None})
    recs.sort(key=lambda r: r["burn_after_pct"])
    recs.append({"action": "status_update", "title": "Draft the customer status update", "mutating": False,
                 "assumption": "Names no customer.", "before_pct": before["failed_pct"], "after_pct": before["failed_pct"],
                 "burn_before_pct": before["budget_burn_pct"], "burn_after_pct": before["budget_burn_pct"],
                 "runbook": {"id": "RB-07", "title": "Customer status update"}})
    return recs
