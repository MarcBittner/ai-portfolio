"""Ring rollout policy as code: lint it like a pull-request check, then gate each ring on actual health."""

import json

from patchguard import drift
from patchguard.fleet import Device, at_target

DEFAULT = {
    "release": "KB5051987",
    "release_age_days": 10,
    "rings": [
        {"name": "ring0-canary", "offer_after_days": 0, "min_success_pct": 80, "max_failed": 1},
        {"name": "ring1-pilot", "offer_after_days": 3, "min_success_pct": 90, "max_failed": 2},
        {"name": "ring2-broad", "offer_after_days": 7, "min_success_pct": 95, "max_failed": 5},
        {"name": "ring3-critical", "offer_after_days": 14, "min_success_pct": 98, "max_failed": 0},
    ],
}
RING_KEYS = {"name", "offer_after_days", "min_success_pct", "max_failed"}


def parse(text: str) -> tuple[dict | None, list[str]]:
    try:
        p = json.loads(text)
    except ValueError as e:
        return None, [f"not valid JSON: {e}"]
    errs = []
    if not isinstance(p, dict) or not isinstance(p.get("rings"), list) or not p["rings"]:
        return None, ["policy needs a non-empty 'rings' list"]
    if not isinstance(p.get("release_age_days"), int) or p["release_age_days"] < 0:
        errs.append("release_age_days must be a non-negative integer")
    prev_after, prev_min = -1, 0
    for i, r in enumerate(p["rings"]):
        if not isinstance(r, dict) or set(r) != RING_KEYS:
            errs.append(f"ring {i}: keys must be exactly {sorted(RING_KEYS)}")
            continue
        n = r["name"]
        if not (isinstance(r["offer_after_days"], int) and r["offer_after_days"] > prev_after):
            errs.append(f"{n}: offer_after_days must increase from ring to ring")
        if not (isinstance(r["min_success_pct"], (int, float)) and 0 <= r["min_success_pct"] <= 100):
            errs.append(f"{n}: min_success_pct must be 0-100")
        elif r["min_success_pct"] < prev_min:
            errs.append(f"{n}: a wider ring may not accept a lower success threshold than the ring before it")
        if not (isinstance(r["max_failed"], int) and r["max_failed"] >= 0):
            errs.append(f"{n}: max_failed must be a non-negative integer")
        if isinstance(r["offer_after_days"], int):
            prev_after = r["offer_after_days"]
        if isinstance(r["min_success_pct"], (int, float)):
            prev_min = r["min_success_pct"]
    if not errs and p["rings"][0]["offer_after_days"] != 0:
        errs.append("the first ring (canary) must be offered on day 0")
    return (None if errs else p), errs


def offered(p: dict) -> dict[int, bool]:
    return {i: p["release_age_days"] >= r["offer_after_days"] for i, r in enumerate(p["rings"])}


def evaluate(p: dict, fleet: list[Device]) -> list[dict]:
    off = offered(p)
    out, blocked_by = [], None
    for i, r in enumerate(p["rings"]):
        members = [d for d in fleet if d.ring == i]
        n = len(members)
        reported = sum(drift.reported_ok(d) for d in members)
        row = {
            "ring": r["name"], "devices": n, "offered": off[i], "reported_pct": round(100 * reported / n, 1) if n else 0.0,
            "actual_pct": None, "failed": 0, "unverified": 0, "decision": "scheduled",
        }
        if off[i]:
            classes = [drift.classify(d, True) for d in members]
            ok = sum(at_target(d) and c in ("healthy", "security-drift") for d, c in zip(members, classes, strict=True))
            row["failed"] = sum(c in ("failed-update", "reboot-stuck") for c in classes)
            row["unverified"] = classes.count("unverified")
            row["actual_pct"] = round(100 * ok / n, 1) if n else 0.0
            if row["failed"] > r["max_failed"]:
                row["decision"] = "halt"
            elif row["actual_pct"] < r["min_success_pct"]:
                row["decision"] = "hold"
            else:
                row["decision"] = "healthy"
        row["gate"] = "blocked" if blocked_by else "open"
        row["blocked_by"] = blocked_by
        if blocked_by is None and row["decision"] in ("halt", "hold"):
            blocked_by = r["name"]
        out.append(row)
    return out
