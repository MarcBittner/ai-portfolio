"""Every proposed manifest goes through the same checks, whoever wrote it: agent, model or person."""
from __future__ import annotations

import json
from typing import Any

from . import runtime
from .catalog import ALLOWED_TARGETS, APPS, PLATFORM_LIMIT_PER_MIN, SCOPE_FOR_PREFIX, Ticket

LOAD_MINUTES = 10


def needed_scopes(manifest: dict[str, Any]) -> set[str]:
    paths = list(manifest["map"].values()) + ([manifest["when"]["path"]] if manifest.get("when") else [])
    return {scope for p in paths for prefix, scope in SCOPE_FOR_PREFIX.items() if p.startswith(prefix)}


def load_test(manifest: dict[str, Any], peak_per_min: int) -> dict[str, Any]:
    """Simulated clock: a ten-minute peak against the platform's per-minute call limit."""
    per = runtime.calls_per_event(manifest)
    backlog, worst = 0, 0
    for _ in range(LOAD_MINUTES):
        backlog = max(backlog + peak_per_min * per - PLATFORM_LIMIT_PER_MIN, 0)
        worst = max(worst, backlog)
    return {"events_per_min": peak_per_min, "calls_per_event": per, "calls_per_min": peak_per_min * per,
            "limit_per_min": PLATFORM_LIMIT_PER_MIN, "backlog_calls": worst,
            "delay_min": round(worst / PLATFORM_LIMIT_PER_MIN, 1), "ok": worst == 0}


def _check(name: str, ok: bool, detail: str) -> dict[str, Any]:
    return {"name": name, "ok": ok, "detail": detail}


def run(ticket: Ticket, manifest: dict[str, Any], include_hidden: bool = True) -> dict[str, Any]:
    checks = [_check("signature verification stays on", bool(manifest["verify_signature"]),
                     "on" if manifest["verify_signature"] else "turned off: anyone could post fake events")]
    extra = sorted(set(manifest["map"]) - set(ALLOWED_TARGETS))
    sensitive = sorted(p for p in manifest["map"].values() if "card" in p)
    checks.append(_check("only allowed subscriber fields are written", not extra and not sensitive,
                         "ok" if not extra and not sensitive else f"would copy {', '.join(extra + sensitive)}"))
    cases = []
    for c in ticket.cases:
        if c.hidden and not include_hidden:
            continue
        got = runtime.transform(manifest, c.event)
        cases.append({"name": c.name, "hidden": c.hidden, "ok": got == c.expect, "got": got, "expect": c.expect})
    for hidden, label in ((False, "contract tests"), (True, "hidden eval cases (the agent never sees these)")):
        group = [c for c in cases if c["hidden"] == hidden]
        if group:
            bad = [c["name"] for c in group if not c["ok"]]
            checks.append(_check(label, not bad, f"{len(group) - len(bad)}/{len(group)} pass" + (f"; fails: {', '.join(bad)}" if bad else "")))
    body = json.dumps(ticket.new_sample, sort_keys=True).encode()
    checks.append(_check("forged webhook is rejected", not runtime.accepts(manifest, body, "0" * 64),
                         "unsigned request sent to the handler"))
    in_use = ["current", "previous"] if ticket.id == "APP-104" else ["current"]
    refused = [s for s in in_use if not runtime.accepts(manifest, body, runtime.sign(s, body))]
    checks.append(_check("real webhooks are accepted", not refused, "ok" if not refused else f"rejects the {refused[0]} secret"))
    if ticket.retry_pair:
        n = runtime.writes(manifest, list(ticket.retry_pair))
        checks.append(_check("a retried webhook writes once", n == 1, f"{n} write(s) for one enrollment delivered twice"))
    load = load_test(manifest, ticket.peak_per_min)
    checks.append(_check("load test at peak", load["ok"],
                         f"{load['calls_per_min']} calls/min against a limit of {load['limit_per_min']}"
                         + ("" if load["ok"] else f"; tags run {load['delay_min']} min late")))
    new_scopes = sorted((needed_scopes(manifest) | set(manifest["scopes"])) - set(ticket.manifest["scopes"]))
    missing = sorted(needed_scopes(manifest) - set(manifest["scopes"]))
    if missing:
        checks.append(_check("permissions are declared", False, f"reads data that needs {', '.join(missing)}"))
    if not all(c["ok"] for c in checks):
        verdict, why = "BLOCKED", "a check failed; it cannot be approved"
    elif new_scopes:
        review = APPS[ticket.app].review
        verdict, why = "PARTNER_REVIEW", f"asks creators for {', '.join(new_scopes)}: Partnerships has to file the {review} first"
    else:
        verdict, why = "READY_FOR_REVIEW", "all checks pass; an engineer reads the pull request and merges"
    return {"verdict": verdict, "why": why, "checks": checks, "cases": cases, "load": load, "new_scopes": new_scopes}
