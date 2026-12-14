"""Cutover wave plan: dependency order, capacity, freeze window, and a gate on open parity defects."""
import math

COMPONENTS = {
    "ident": {"title": "Identity link (identity provider subjects)", "effort": 6, "cap": 3, "risk": 1, "deps": [], "needs": ["C4"]},
    "orders": {"title": "Order feed from the CRM into the entitlement service", "effort": 8, "cap": 4, "risk": 2, "deps": [], "needs": ["C3"]},
    "course": {"title": "Course access entitlements", "effort": 10, "cap": 4, "risk": 2, "deps": ["ident", "orders"], "needs": ["C1", "C3", "C9", "C8"]},
    "attempt": {"title": "Certification attempt entitlements", "effort": 6, "cap": 2, "risk": 2, "deps": ["course"], "needs": ["C2"]},
    "admin": {"title": "Support admin console", "effort": 8, "cap": 3, "risk": 1, "deps": ["course", "attempt"], "needs": []},
    "retire": {"title": "Retire the legacy enrollment tables", "effort": 4, "cap": 2, "risk": 3, "deps": ["admin"], "needs": ["C5", "C6"]},
}


def plan(report: dict, engineers: int = 6, freeze_start: int = 4, freeze_end: int = 7) -> dict:
    engineers = max(1, min(engineers, 20))
    if freeze_end < freeze_start:
        freeze_start, freeze_end = freeze_end, freeze_start
    done: set[str] = set()
    order: list[str] = []
    while len(order) < len(COMPONENTS):
        ready = sorted((k for k, c in COMPONENTS.items() if k not in done and set(c["deps"]) <= done),
                       key=lambda k: (COMPONENTS[k]["risk"], k))
        order.append(ready[0])
        done.add(ready[0])
    week, waves, blocked_seen = 0, [], None
    for i, k in enumerate(order, 1):
        c = COMPONENTS[k]
        weeks = math.ceil(c["effort"] / min(engineers, c["cap"]))
        cut = week + weeks
        held = False
        if freeze_start <= cut <= freeze_end:
            cut, held = freeze_end + 1, True
        open_ = {n: report["open_causes"].get(n, 0) for n in c["needs"] if report["open_causes"].get(n, 0)}
        migration = [n for n in open_ if n not in ("C5", "C6")]
        if migration:
            status, why = "blocked", "open defects: " + ", ".join(f"{n} x{open_[n]}" for n in migration)
        elif open_:
            status, why = "signoff", "legacy over-grants need business sign-off: " + ", ".join(f"{n} x{v}" for n, v in open_.items())
        else:
            status, why = "ready", "no open defects for this slice"
        if blocked_seen and status == "ready":
            status, why = "waiting", f"behind {blocked_seen}"
        if status == "blocked" and not blocked_seen:
            blocked_seen = k
        waves.append({"wave": i, "id": k, "title": c["title"], "start_week": week, "cutover_week": cut, "weeks": weeks,
                      "held_for_freeze": held, "status": status, "why": why, "needs": c["needs"],
                      "rollback": f"route flag {k}-new off sends reads back to the legacy tables"})
        week = cut
    return {"engineers": engineers, "freeze": [freeze_start, freeze_end], "waves": waves, "finish_week": week,
            "first_blocked": blocked_seen}
