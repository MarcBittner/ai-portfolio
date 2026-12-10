"""Run the baseline over a plan and emit one hash-chained evidence record per control per resource."""

from __future__ import annotations

import datetime as dt
import hashlib
import json

from .controls import BY_ID, CONTROLS
from .plan import Plan

MAX_EXCEPTION_DAYS = 90
GENESIS = "0" * 64


class ExceptionRefused(ValueError):
    pass


def _digest(obj) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def validate_exception(exc: dict, today: dt.date) -> dict:
    owner, reason = str(exc.get("owner", "")).strip(), str(exc.get("reason", "")).strip()
    if exc.get("control") not in BY_ID or not str(exc.get("resource", "")):
        raise ExceptionRefused("an exception names one control and one resource")
    if len(owner) < 2 or len(reason) < 10:
        raise ExceptionRefused("an exception needs a named owner and a reason of at least 10 characters")
    try:
        expires = dt.date.fromisoformat(str(exc.get("expires", "")))
    except ValueError as err:
        raise ExceptionRefused("expiry must be a date, YYYY-MM-DD") from err
    if not today < expires <= today + dt.timedelta(days=MAX_EXCEPTION_DAYS):
        raise ExceptionRefused(f"expiry must be in the future and within {MAX_EXCEPTION_DAYS} days")
    return {"control": exc["control"], "resource": str(exc["resource"]), "owner": owner[:60], "reason": reason[:200],
            "expires": expires.isoformat()}


def run(doc: dict, exceptions: list[dict] | None = None, previous: list[str] | None = None,
        now: dt.datetime | None = None) -> dict:
    now = now or dt.datetime.now(dt.UTC)
    plan = Plan.parse(doc)
    accepted = {}
    for exc in exceptions or []:
        clean = validate_exception(exc, now.date())
        accepted[(clean["control"], clean["resource"])] = clean
    plan_hash = _digest(doc)
    records: list[dict] = []
    gaps: list[dict] = []
    prev = GENESIS
    for res in sorted(plan.resources.values(), key=lambda r: r.address):
        if not res.live:
            continue
        applicable = [c for c in CONTROLS if res.type in c.types]
        if not applicable:
            gaps.append({"resource": res.address, "type": res.type})
        for control in applicable:
            passed, observed = control.check(res)
            exception = None if passed else accepted.get((control.id, res.address))
            record = {
                "record": len(records) + 1, "control": control.id, "title": control.title, "family": control.family,
                "nist_800_53": control.nist, "resource": res.address, "cloud": res.cloud,
                "result": "pass" if passed else "excepted" if exception else "fail",
                "expected": control.expected, "observed": observed, "exception": exception,
                "plan_sha256": plan_hash, "collected_at": now.isoformat(timespec="seconds"), "prev": prev,
            }
            record["hash"] = prev = _digest(record)
            records.append(record)

    open_keys = sorted(f"{r['control']} {r['resource']}" for r in records if r["result"] == "fail")
    tracking = None
    if previous is not None:
        passing = {f"{r['control']} {r['resource']}" for r in records if r["result"] == "pass"}
        before, current = set(previous), set(open_keys)
        excepted = {f"{r['control']} {r['resource']}" for r in records if r["result"] == "excepted"}
        gone = before - current - excepted
        tracking = {"closed": sorted(gone & passing), "still_open": sorted(before & current),
                    "new": sorted(current - before),
                    # A finding whose resource left the plan is not evidence of a fix.
                    "missing_from_plan": sorted(gone - passing)}

    recurring = []
    for control in CONTROLS:
        hits = [r["resource"] for r in records if r["control"] == control.id and r["result"] != "pass"]
        if len(hits) > 1:
            recurring.append({"control": control.id, "title": control.title, "resources": hits, "systemic_fix": control.systemic})

    count = {k: sum(r["result"] == k for r in records) for k in ("pass", "fail", "excepted")}
    return {"summary": {**count, "checks": len(records), "resources": len(plan.resources), "not_assessed": len(gaps)},
            "records": records, "open": open_keys, "gaps": gaps, "recurring": recurring, "tracking": tracking,
            "head_hash": prev, "plan_sha256": plan_hash}


def verify(records: list[dict]) -> dict:
    prev = GENESIS
    for i, record in enumerate(records):
        body = {k: v for k, v in record.items() if k != "hash"}
        if record.get("prev") != prev or _digest(body) != record.get("hash"):
            return {"intact": False, "broken_at": i + 1, "checked": len(records)}
        prev = record["hash"]
    return {"intact": True, "broken_at": None, "checked": len(records)}
