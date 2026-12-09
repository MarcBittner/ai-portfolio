"""Run every check, propose patches, re-check them, and write a hash-chained log of the read-only calls the preflight agent made."""

from __future__ import annotations

import copy
import hashlib
import json

from .checks import CHECKS, RUN
from .model import Doc, PreflightError, dump, parse

AGENT_CREDENTIAL = {
    "role": "preflight-readonly", "ttl_minutes": 15, "writes_allowed": 0,
    "actions": sorted({a for _t, a in CHECKS.values()}),
}


class Blocked(Exception):
    pass


class Stale(Exception):
    pass


def _set(raw: dict, path: str, value: object) -> None:
    node: object = raw
    parts = path.split(".")
    for p in parts[:-1]:
        node = node[int(p)] if isinstance(node, list) else node.setdefault(p, {})
    if isinstance(node, list):
        node[int(parts[-1])] = value
    else:
        node[parts[-1]] = value


def apply_patch(d: Doc, patch: list[tuple[str, object]]) -> Doc:
    raw = copy.deepcopy(d.raw)
    for path, value in patch:
        if value is not None:
            _set(raw, path, value)
    return Doc(raw)


def run_checks(d: Doc) -> tuple[list[dict], dict[str, int]]:
    findings, counts = [], {}
    for code, fn in RUN:
        got = fn(d)
        counts[code] = len(got)
        findings += got
    return findings, counts


def chain(entries: list[dict]) -> list[dict]:
    prev, out = "0" * 64, []
    for i, e in enumerate(entries, 1):
        e = {**e, "seq": i, "prev": prev}
        e["hash"] = hashlib.sha256((prev + json.dumps({k: v for k, v in e.items() if k not in ("hash",)}, sort_keys=True)).encode()).hexdigest()
        prev = e["hash"]
        out.append(e)
    return out


def plan_hash(findings: list[dict]) -> str:
    return hashlib.sha256(json.dumps([[f["code"], f["fix"], f["patch"]] for f in findings], sort_keys=True).encode()).hexdigest()[:16]


def review(text: str) -> dict:
    d = parse(text)
    findings, counts = run_checks(d)
    for i, f in enumerate(findings, 1):
        f["id"] = f"P{i}"
        alone, _ = run_checks(apply_patch(d, f["patch"]))
        before = {(x["code"], x["title"]) for x in findings}
        f["verified"] = bool(f["patch"]) and (f["code"], f["title"]) not in {(x["code"], x["title"]) for x in alone} and {(x["code"], x["title"]) for x in alone} <= before
    fixed = apply_patch(d, [p for f in findings for p in f["patch"]])
    left, _ = run_checks(fixed)
    ledger = chain([{"actor": AGENT_CREDENTIAL["role"], "action": CHECKS[c][1], "target": c, "outcome": "fail" if counts[c] else "pass"} for c, _fn in RUN])
    owners = {"customer action": [f for f in findings if f["owner"] == "customer action"], "install config": [f for f in findings if f["owner"] == "install config"]}
    return {
        "title": d.raw["title"], "customer": d.raw["customer"], "install": d.install, "ready": not findings,
        "checks": [{"code": c, "name": CHECKS[c][0], "failed": counts[c], "status": "fail" if counts[c] else "pass"} for c, _fn in RUN],
        "findings": findings, "customer_requests": len(owners["customer action"]), "install_changes": len(owners["install config"]),
        "proposed": {"hash": plan_hash(findings), "findings_left": [f"{x['code']}" for x in left], "ready": not left, "document": dump(fixed.raw), "original": dump(d.raw)},
        "credential": AGENT_CREDENTIAL, "ledger": ledger,
    }


def request_changes(text: str, approver: str, hash_: str) -> dict:
    if not approver.strip():
        raise PreflightError("an approver name is required before any request goes to the customer")
    rev = review(text)
    cust = [f for f in rev["findings"] if f["owner"] == "customer action"]
    if not cust:
        raise Blocked("nothing to request: no finding needs a customer action")
    if hash_ != rev["proposed"]["hash"]:
        raise Stale("the plan changed since it was reviewed; review it again")
    entries = [{"actor": approver.strip(), "action": "approve", "target": f"plan {hash_}", "outcome": "approved"}]
    entries += [{"actor": "preflight-agent", "action": "draft-change-request", "target": f["code"], "outcome": "drafted, not sent (simulated)"} for f in cust]
    return {"approver": approver.strip(), "requests": [{"code": f["code"], "ask": f["fix"], "evidence": f["evidence"]} for f in cust], "audit": chain(entries), "sent": False}
