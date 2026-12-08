"""Counterfactual diagnosis of a failing POC configuration: the cause is the single fix that clears the failure."""
from __future__ import annotations

import copy
import difflib
from datetime import date, timedelta
from typing import Any

from .data import AS_OF, BACKENDS, corpus_by_id, hosts
from .metrics import benchmark
from .poc import extract_requirements, validate

RECALL_CHECKS = ("every question gets results", "top-")


def _recall_failing(val: dict[str, Any]) -> bool:
    return any(not c["ok"] and c["check"].startswith(RECALL_CHECKS) for c in val["checks"])


def _failing_queries(prospect: dict[str, Any], val: dict[str, Any]) -> list[str]:
    gold_by_q = {q["id"]: q for q in prospect["questions"]}
    return [x["qid"] for x in val["per_query"] if x["recall"] < 1 and gold_by_q[x["qid"]]["gold"]]


def _fixes(prospect: dict[str, Any], cfg: dict[str, Any], val: dict[str, Any]) -> list[tuple[str, dict[str, Any], str]]:
    known = hosts()
    req = extract_requirements(prospect)
    fixes: list[tuple[str, dict[str, Any], str]] = []
    bad = [d for d in cfg.get("include_domains") or [] if d not in known]
    if bad:
        c = copy.deepcopy(cfg)
        notes = []
        for d in bad:
            near = difflib.get_close_matches(d, sorted(known), n=1, cutoff=0.8)
            if near:
                c["include_domains"] = [near[0] if x == d else x for x in c["include_domains"]]
                notes.append(f"'{d}' matches no indexed domain; closest is '{near[0]}'")
        if notes:
            fixes.append(("domain_typo", c, "; ".join(notes) + "."))
    allow = set(cfg.get("include_domains") or [])
    if allow:
        corpus = corpus_by_id()
        need = {corpus[g]["host"] for q in prospect["questions"] if q["id"] in _failing_queries(prospect, val)
                for g in q["gold"] if corpus[g]["host"] not in allow}
        if need:
            c = copy.deepcopy(cfg)
            c["include_domains"] = sorted(allow | need)
            fixes.append(("domain_missing", c, f"the allowlist excludes {', '.join(sorted(need))}, which hosts the answers."))
    if req["fresh_days"]:
        start = (date.fromisoformat(AS_OF) - timedelta(days=req["fresh_days"])).isoformat()
        if cfg.get("start_published_date") and cfg["start_published_date"] > start:
            c = copy.deepcopy(cfg)
            c["start_published_date"] = start
            fixes.append(("date_window", c, f"start_published_date {cfg['start_published_date']} cuts off answers "
                                            f"inside the {req['fresh_days']}-day window; use {start}."))
    if int(cfg.get("num_results", 5)) < 5:
        c = copy.deepcopy(cfg)
        c["num_results"] = 5
        fixes.append(("num_results", c, f"num_results {cfg['num_results']} is too small for the pilot target; use 5."))
    win = benchmark(prospect["id"])["winner"]
    if cfg["backend"] != win:
        c = copy.deepcopy(cfg)
        c["backend"] = win
        fixes.append(("backend_weak", c, f"{BACKENDS[cfg['backend']]['label']} misses the pilot target on these "
                                         f"questions; the benchmark winner is {BACKENDS[win]['label']}."))
    return fixes


def diagnose(prospect: dict[str, Any], cfg: dict[str, Any]) -> dict[str, Any]:
    val = validate(prospect, cfg)
    if val["ready"]:
        return {"cause": "healthy", "fix": None, "detail": "Every check passes.", "validation": val, "evidence": []}
    failing = val["failing"]
    bench = benchmark(prospect["id"])
    req = bench["requirements"]
    if _recall_failing(val):
        evidence = [{"qid": q, "recall": next(x["recall"] for x in val["per_query"] if x["qid"] == q)}
                    for q in _failing_queries(prospect, val)]
        for cause, fixed, detail in _fixes(prospect, cfg, val):
            after = validate(prospect, fixed)
            if not _recall_failing(after):
                return {"cause": cause, "fix": fixed, "detail": detail, "validation": val, "evidence": evidence,
                        "after_fix_ready": after["ready"]}
        return {"cause": "inconclusive", "fix": None, "evidence": evidence, "validation": val,
                "detail": "No single change clears the recall failure; escalate to the deployment engineer."}
    if any(c.startswith("monthly cost") for c in failing):
        ok = [r for r in bench["rows"] if not r["blocked_by"]]
        alt = max(ok, key=lambda r: r["score"])["backend"] if ok else None
        fixed = {**cfg, "backend": alt} if alt else None
        return {"cause": "cost_budget", "fix": fixed, "validation": val, "evidence": [],
                "detail": f"{BACKENDS[cfg['backend']]['label']} costs more than ${req['monthly_budget']:,} a month at "
                          "the stated volume." + (f" {BACKENDS[alt]['label']} fits." if alt else "")}
    if any(c.startswith("p95 latency") for c in failing):
        ok = [r for r in bench["rows"] if not r["blocked_by"]]
        alt = max(ok, key=lambda r: r["score"])["backend"] if ok else None
        fixed = {**cfg, "backend": alt} if alt else None
        return {"cause": "latency_budget", "fix": fixed, "validation": val, "evidence": [],
                "detail": f"{BACKENDS[cfg['backend']]['label']} is over the {req['p95_budget_ms']} ms p95 budget."}
    return {"cause": "inconclusive", "fix": None, "validation": val, "evidence": [],
            "detail": "The failing check has no known cause; escalate."}
