"""Propose a spec that clears the findings, and only keep a fix that holds when the spec is checked again."""

from __future__ import annotations

from . import checks, cost
from .spec import SECRET_WORDS, Service


def _limits(s: Service) -> Service:
    return s.model_copy(update={"cpu_limit": s.cpu_limit or round(s.cpu_request * 2, 3), "mem_limit_mb": s.mem_limit_mb or s.mem_request_mb * 2})


def _replicas(s: Service) -> Service:
    return s.model_copy(update={"replicas": max(2, s.replicas)})


def _root(s: Service) -> Service:
    return s.model_copy(update={"run_as_root": False})


def _secrets(s: Service) -> Service:
    moved = [k for k in s.env if SECRET_WORDS.search(k)]
    return s.model_copy(update={"env": {k: v for k, v in s.env.items() if k not in moved}, "secret_env": s.secret_env + [k for k in moved if k not in s.secret_env]})


def _health(s: Service) -> Service:
    return s.model_copy(update={"health_path": "/health"})


def _clouds(s: Service) -> Service:
    best = cost.cheapest_subset(s)
    return s.model_copy(update={"clouds": best}) if best else s


SIMPLE = {
    "NO_RESOURCE_LIMITS": ("Set limits at 2x requests", _limits),
    "SINGLE_REPLICA_SLO": ("Run 2 replicas spread over zones", _replicas),
    "RUNS_AS_ROOT": ("Run as non-root", _root),
    "PLAINTEXT_SECRET": ("Move secrets to secret_env (External Secrets)", _secrets),
    "NO_HEALTH_PATH": ("Declare /health", _health),
}
CLOUD_FIX = ("Use the cheapest set of clouds that meets SLO and budget", _clouds)


def propose(s: Service) -> dict:
    ids = {f["id"] for f in checks.spec_findings(s)}
    fixed, applied = s, []
    for fid, (label, fn) in SIMPLE.items():
        if fid in ids:
            fixed = fn(fixed)
            applied.append({"id": fid, "summary": label})
    if ids & {"SLO_UNREACHABLE", "OVER_BUDGET"} or {f["id"] for f in checks.spec_findings(fixed)} & {"SLO_UNREACHABLE", "OVER_BUDGET"}:
        after = CLOUD_FIX[1](fixed)
        if after.clouds != fixed.clouds:
            applied.append({"id": "SLO_UNREACHABLE" if "SLO_UNREACHABLE" in ids else "OVER_BUDGET", "summary": f"{CLOUD_FIX[0]}: {'+'.join(after.clouds)}"})
        fixed = after
    left = [f for f in checks.spec_findings(fixed)]
    return {"spec": fixed, "applied": applied, "left": left}
