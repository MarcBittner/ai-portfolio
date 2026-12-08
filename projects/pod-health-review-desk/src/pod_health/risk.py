"""Delivery-risk scan. A threshold scanner raises candidates; a verifier checks the
records that legitimately explain each one (leave, a planned unblock date, a recorded deferral)."""
from __future__ import annotations

from datetime import date, timedelta

from pod_health.data import AS_OF, ITEMS, PEOPLE

STALE_DAYS = 5
BLOCKED_DAYS = 3
UNOWNED_DAYS = 7
SLIP_FACTOR = 2
SCOPE_CHANGES = 3
UNBLOCK_WINDOW = 7


def _d(s: str) -> date:
    return date.fromisoformat(s)


def _days(a: str, b: str = AS_OF) -> int:
    return (_d(b) - _d(a)).days


def scan(items: list[dict] | None = None) -> list[dict]:
    out = []
    for it in items or ITEMS:
        if it["status"] == "done":
            continue
        base = {"item": it["id"], "title": it["title"], "owner": it["owner"], "priority": it["priority"]}
        if it["status"] == "blocked":
            n = _days(it["blocked_since"])
            if n >= BLOCKED_DAYS:
                out.append({**base, "kind": "blocked", "days": n, "detail": f"blocked {n} days on {it['blocked_on']}"})
        elif it["status"] == "ready" and not it["owner"]:
            n = _days(it["ready_since"])
            if n >= UNOWNED_DAYS:
                out.append({**base, "kind": "unowned", "days": n, "detail": f"ready {n} days with no owner"})
        elif it["status"] == "in_progress":
            n = _days(it["updated"])
            if n > STALE_DAYS:
                out.append({**base, "kind": "stalled", "days": n, "detail": f"no update in {n} days"})
            el = _days(it["started"])
            if el > SLIP_FACTOR * it["est_days"]:
                out.append({**base, "kind": "slipping", "days": el,
                            "detail": f"{el} days elapsed against a {it['est_days']}-day estimate"})
            why = []
            if it["scope_changes"] >= SCOPE_CHANGES:
                why.append(f"re-scoped {it['scope_changes']} times")
            if not it["acceptance"]:
                why.append("no written acceptance criteria")
            if why:
                out.append({**base, "kind": "poorly_scoped", "days": it["scope_changes"],
                            "detail": " and ".join(why)})
    return out


def verify(findings: list[dict]) -> list[dict]:
    by_id = {i["id"]: i for i in ITEMS}
    res = []
    for f in findings:
        it = by_id[f["item"]]
        verdict, why = "verified", ""
        pto = PEOPLE.get(it["owner"] or "", {}).get("pto")
        on_leave = bool(pto) and pto[0] <= AS_OF <= pto[1] and _d(it["updated"]) >= _d(pto[0]) - timedelta(days=1)
        if f["kind"] == "stalled" and on_leave:
            verdict, why = "dropped", f"owner on approved leave {pto[0]} to {pto[1]}; the silence is the leave"
        elif f["kind"] in ("stalled", "slipping") and it.get("deferred_by"):
            verdict, why = "dropped", f"deferred by decision: {it['deferred_by']}"
        elif f["kind"] == "blocked" and it.get("unblock_date") and 0 <= _days(AS_OF, it["unblock_date"]) <= UNBLOCK_WINDOW:
            verdict, why = "dropped", f"external dependency with a planned unblock on {it['unblock_date']}"
        res.append({**f, "verdict": verdict, "why": why})
    return res


def run(verifier: bool = True) -> list[dict]:
    res = verify(scan())
    return [r for r in res if r["verdict"] == "verified"] if verifier else res


def load() -> dict:
    """Open items per person, for assignment advice."""
    wip: dict[str, int] = {k: 0 for k in PEOPLE}
    for it in ITEMS:
        if it["owner"] and it["status"] in ("in_progress", "blocked"):
            wip[it["owner"]] += 1
    return wip
