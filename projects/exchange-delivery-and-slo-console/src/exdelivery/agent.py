"""Incident investigation: run each hypothesis's read-only tests, score them in code, retrieve the runbook section.

The conclusion comes from the scores. Nothing here calls a model."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from . import tools
from .runbooks import INDEX
from .telemetry import OBJECTIVE_P99_MS, Scenario

Ctx = Callable[[str], dict]


@dataclass
class Test:
    eid: str
    desc: str
    pred: Callable[[Ctx], bool]
    weight: int = 1
    exclude: bool = False


def _inc(ctx: Ctx, name: str) -> float:
    return ctx(f"metric:{name}")["incident"]


def _ratio(ctx: Ctx, name: str) -> float:
    return ctx(f"metric:{name}")["ratio"]


def _deploy_near_onset(ctx: Ctx) -> bool:
    onset = ctx("metric:p99_ms")["onset"]
    return onset is not None and any(0 <= onset - d["t"] <= 12 for d in ctx("events:deploys")["deploys"])


def _version_split(ctx: Ctx) -> bool:
    return _inc(ctx, "p99_new") >= 1.5 * _inc(ctx, "p99_old")


HYPOTHESES: dict[str, dict] = {
    "bad_deploy": {"label": "A release made order handling slower", "runbook": "rb-deploy-rollback", "tests": [
        Test("events:deploys", "a deploy landed within 12 minutes before the latency onset", _deploy_near_onset, 3),
        Test("metric:p99_new", "the newest version is at least 1.5x slower than the previous one on the same traffic", _version_split, 3),
        Test("metric:err_pct", "error rate is at least 5x baseline", lambda c: _ratio(c, "err_pct") >= 5, 1),
        Test("metric:ws_conn_pct", "edge saturation would explain it instead (connections >= 90% and CPU >= 85%)", lambda c: _inc(c, "ws_conn_pct") >= 90 and _inc(c, "cpu_pct") >= 85, 1, True),
        Test("metric:dep_err_pct", "a dependency failing would explain it instead (>= 10% errors)", lambda c: _inc(c, "dep_err_pct") >= 10, 1, True),
    ]},
    "saturation": {"label": "The edge ran out of capacity under event load", "runbook": "rb-edge-saturation", "tests": [
        Test("metric:cpu_pct", "CPU is at least 85%", lambda c: _inc(c, "cpu_pct") >= 85, 2),
        Test("metric:ws_conn_pct", "connection use is at least 90%", lambda c: _inc(c, "ws_conn_pct") >= 90, 2),
        Test("metric:kafka_lag", "consumer lag is at least 5x baseline", lambda c: _ratio(c, "kafka_lag") >= 5, 1),
        Test("terraform:plan", "a scaling-limit drift would explain it instead", lambda c: c("terraform:plan")["scaling_drift"], 1, True),
        Test("metric:p99_new", "the slowdown is specific to one version (a release would explain it instead)", _version_split, 1, True),
    ]},
    "dependency_failure": {"label": "The settlement gateway is failing", "runbook": "rb-dependency-failover", "tests": [
        Test("metric:dep_err_pct", "gateway error rate is at least 10%", lambda c: _inc(c, "dep_err_pct") >= 10, 3),
        Test("metric:dep_p99_ms", "gateway p99 is at least 5x baseline", lambda c: _ratio(c, "dep_p99_ms") >= 5, 2),
        Test("logs:timeout", "at least 5 upstream timeout log lines", lambda c: c("logs:timeout")["count"] >= 5, 1),
        Test("metric:cpu_pct", "our own CPU is saturated (a capacity problem would explain it instead)", lambda c: _inc(c, "cpu_pct") >= 85, 1, True),
    ]},
    "config_drift": {"label": "A manual change capped the autoscaler", "runbook": "rb-config-drift", "tests": [
        Test("terraform:plan", "the Terraform plan shows drift on a scaling limit", lambda c: c("terraform:plan")["scaling_drift"], 4),
        Test("metric:hpa_max", "autoscaler max replicas fell to half or less of baseline", lambda c: _ratio(c, "hpa_max") <= 0.5, 2),
        Test("metric:cpu_pct", "CPU is at least 80%", lambda c: _inc(c, "cpu_pct") >= 80, 1),
        Test("metric:p99_new", "the slowdown is specific to one version (a release would explain it instead)", _version_split, 1, True),
    ]},
    "noisy_alert": {"label": "The alert threshold is tighter than the SLO", "runbook": "rb-alert-tuning", "tests": [
        Test("alerts:history", "the alert fired at least 5 times in 90 minutes", lambda c: c("alerts:history")["fires"] >= 5, 2),
        Test("metric:p99_ms", f"p99 stays under the {OBJECTIVE_P99_MS:g} ms objective", lambda c: _inc(c, "p99_ms") < OBJECTIVE_P99_MS, 2),
        Test("metric:err_pct", "error rate is under 2x baseline", lambda c: _ratio(c, "err_pct") < 2, 1),
        Test("events:maintenance", "a maintenance window covers the alert (a probe blip would explain it instead)", lambda c: bool(c("events:maintenance")["covering"]), 1, True),
    ]},
    "false_alarm": {"label": "Probe failure during planned maintenance; users unaffected", "runbook": "rb-probe-maintenance", "tests": [
        Test("events:maintenance", "a maintenance window covers the alert", lambda c: bool(c("events:maintenance")["covering"]), 3),
        Test("metric:p99_ms", "real order p99 is under 1.2x baseline", lambda c: _ratio(c, "p99_ms") < 1.2, 2),
        Test("alerts:history", "the alert fired once", lambda c: c("alerts:history")["fires"] <= 1, 1),
        Test("alerts:history", "the alert fired repeatedly (flapping would explain it instead)", lambda c: c("alerts:history")["fires"] >= 5, 1, True),
    ]},
}

MIN_SCORE = 0.7


def investigate(s: Scenario) -> dict:
    cache: dict[str, dict] = {}

    def ctx(eid: str) -> dict:
        if eid not in cache:
            cache[eid] = tools.resolve(s, eid)
        return cache[eid]

    steps, hyps = [], []
    for hid, h in HYPOTHESES.items():
        got = total = 0
        ruled_out = False
        for test in h["tests"]:
            held = bool(test.pred(ctx))
            if test.exclude:
                outcome = "contradicts" if held else "neutral"
                ruled_out |= held
            else:
                total += test.weight
                got += test.weight if held else 0
                outcome = "supports" if held else "does not support"
            steps.append({"n": len(steps) + 1, "hypothesis": hid, "tool": test.eid, "check": test.desc, "outcome": outcome, "evidence": test.eid, "summary": ctx(test.eid)["summary"]})
        support = [t.eid for t in h["tests"] if not t.exclude and t.pred(ctx)]
        hyps.append({"id": hid, "label": h["label"], "score": round(got / total, 2), "ruled_out": ruled_out, "support": sorted(set(support))})
    eligible = [h for h in hyps if not h["ruled_out"] and h["score"] >= MIN_SCORE]
    eligible.sort(key=lambda h: -h["score"])
    best = eligible[0] if eligible else None
    if best is None:
        conclusion = {"root_cause": None, "label": "Inconclusive: no hypothesis cleared the bar; escalate to a human", "score": max(h["score"] for h in hyps), "verdict": "inconclusive", "evidence": []}
        runbook = None
    else:
        verdict = "no_action" if best["id"] == "false_alarm" else "action"
        conclusion = {"root_cause": best["id"], "label": best["label"], "score": best["score"], "verdict": verdict, "evidence": best["support"]}
        query = " ".join(ctx(e)["summary"] for e in best["support"])
        hits = INDEX.search(query, 3)
        runbook = hits[0] if hits else None
    return {"scenario": s.id, "title": s.title, "alert": s.alert, "steps": steps, "hypotheses": hyps, "conclusion": conclusion, "runbook": runbook}
