"""Hard rules a policy change must pass. No model output or operator text can waive them."""

from __future__ import annotations

from dataclasses import asdict, fields, replace

from .scenarios import Policy, Scenario
from .sim import OVERHEAD, PRICE, SLOTS

BOUNDS = {"min_workers": (0, 500), "max_workers": (1, 500), "backlog_per_worker": (1, 50), "warm_pool": (0, 100), "spot_share": (0.0, 1.0), "tenant_cap": (0.1, 1.0)}
CHOICES = {"isolation": tuple(OVERHEAD), "sharing": tuple(SLOTS)}


class BadPolicy(ValueError):
    pass


def apply_changes(base: Policy, changes: dict) -> Policy:
    if not isinstance(changes, dict) or not changes:
        raise BadPolicy("no changes given")
    known = {f.name for f in fields(Policy)}
    out = asdict(base)
    for key, value in changes.items():
        if key not in known:
            raise BadPolicy(f"unknown field {str(key)[:40]!r}")
        if key in CHOICES:
            if value not in CHOICES[key]:
                raise BadPolicy(f"{key} {str(value)[:20]!r} is not allowed; it must be one of {', '.join(CHOICES[key])}")
        elif key == "checkpoint":
            if not isinstance(value, bool):
                raise BadPolicy("checkpoint must be true or false")
        else:
            lo, hi = BOUNDS[key]
            whole = isinstance(lo, int)
            if isinstance(value, bool) or not isinstance(value, int if whole else (int, float)) or not lo <= value <= hi:
                raise BadPolicy(f"{key} must be {'a whole number' if whole else 'a number'} from {lo} to {hi}")
        out[key] = value
    return replace(base, **out)


def check(sc: Scenario, p: Policy) -> list[dict]:
    found = []

    def block(rule: str, why: str) -> None:
        found.append({"rule": rule, "why": why})

    untrusted = [t.name for t in sc.tenants if not t.trusted]
    if untrusted and p.isolation == "container":
        block("isolation", f"{', '.join(untrusted)} runs untrusted code: a shared-kernel container is not a tenant boundary")
    if untrusted and p.sharing == "timeslice":
        block("accelerator-sharing", "time-slicing gives no memory isolation between tenants, and an untrusted tenant is on this pool")
    if sc.kind == "cpu" and p.sharing != "none":
        block("accelerator-sharing", "sharing modes apply to accelerator pools only")
    longest = max(t.duration for t in sc.tenants)
    if p.spot_share > 0.25 and longest >= 60 and not p.checkpoint:
        block("spot-durability", f"{int(p.spot_share * 100)}% spot with {longest}s activities and no checkpoint loses the whole attempt on reclaim")
    if p.spot_share > 0.8:
        block("spot-supply", "more than 80% spot leaves no floor when the spot market is exhausted")
    if p.max_workers > sc.quota:
        block("quota", f"max_workers {p.max_workers} is above the region quota of {sc.quota}")
    hourly = (p.max_workers + p.warm_pool) * PRICE[sc.kind] * OVERHEAD[p.isolation] * (1 - 0.65 * p.spot_share)
    if hourly > sc.budget_per_hour:
        block("budget", f"worst case ${hourly:.2f}/hour is above the ${sc.budget_per_hour:.2f}/hour budget")
    if p.min_workers > p.max_workers:
        block("shape", "min_workers is above max_workers")
    return found
