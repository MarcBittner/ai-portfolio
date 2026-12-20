from __future__ import annotations

SHARED_FANOUT = 3


class BadRepo(ValueError):
    pass


def _closure(units: dict[str, dict], start: set[str]) -> set[str]:
    seen = set(start)
    changed = True
    while changed:
        changed = False
        for n, u in units.items():
            if n not in seen and seen & set(u.get("deps", [])):
                seen.add(n)
                changed = True
    return seen


def _order(units: dict[str, dict], names: set[str]) -> list[str]:
    done: list[str] = []
    left = set(names)
    while left:
        ready = sorted(n for n in left if not (set(units[n].get("deps", [])) & left))
        if not ready:
            raise BadRepo("dependency cycle between: " + ", ".join(sorted(left)))
        done += ready
        left -= set(ready)
    return done


def plan_change(repo: dict, changed: list[str]) -> dict:
    units = {u["path"]: u for u in repo.get("units", [])}
    for n, u in units.items():
        for d in u.get("deps", []):
            if d not in units:
                raise BadRepo(f"{n} depends on {d}, which is not in the repo")
    modules = repo.get("modules", {})
    direct: set[str] = set()
    for f in changed:
        for n, u in units.items():
            if f.startswith(n + "/") or f in u.get("extra_files", []):
                direct.add(n)
            m = u.get("module")
            if m and (f.startswith(m + "/") or f == m):
                direct.add(n)
    affected = _closure(units, direct)
    order = _order(units, affected)
    notes: list[dict] = []
    for m, info in modules.items():
        users = [n for n, u in units.items() if u.get("module") == m]
        if any(f.startswith(m + "/") for f in changed) and len(users) >= SHARED_FANOUT:
            canary = info.get("canary", "one environment")
            notes.append({"severity": "high", "message": f"Module {m} is used by {len(users)} units. Apply it to {canary} first and let the rest wait for a second approval."})
    for n in order:
        u = units[n]
        if u.get("stateful") and n in affected:
            notes.append({"severity": "high", "message": f"{n} owns stateful resources ({u['stateful']}). Plan output must be read by a human, auto-apply is off for this unit."})
        if u.get("locked_by"):
            notes.append({"severity": "medium", "message": f"{n} state is locked by {u['locked_by']}. Plan will wait; do not force-unlock."})
    untouched = sorted(set(units) - affected)
    auto = [n for n in order if not units[n].get("stateful")]
    return {
        "plan_on_pr": order,
        "apply_on_merge": auto,
        "needs_human_apply": [n for n in order if units[n].get("stateful")],
        "skipped": untouched,
        "notes": notes,
        "ci_minutes_saved_pct": round(100 * len(untouched) / len(units)) if units else 0,
    }
