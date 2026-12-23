"""Would a change or outage leave a bid run without enough healthy time before its deadline?"""

from __future__ import annotations

from .data import BACKLOG, BIDS, COMPONENTS, HELM_RELEASES, RESOURCE_TYPES

DAY = 24 * 60
TIGHT = 30
STEP = 15


def clock(minute: int) -> str:
    return f"{minute // 60 % 24:02d}:{minute % 60:02d}"


def depends_on(component: str, target: str) -> bool:
    return component == target or any(depends_on(n, target) for n in COMPONENTS[component]["needs"])


def bid_uses(bid: dict, component: str) -> bool:
    return any(depends_on(need, component) for need in bid["needs"])


def slack(bid: dict, windows: list[tuple[int, int]]) -> int:
    """Spare minutes in the longest healthy gap between data ready and deadline. Negative means the bid is missed."""
    cursor, best = bid["ready"], 0
    for start, end in sorted(windows):
        best = max(best, min(start, bid["deadline"]) - cursor)
        cursor = max(cursor, end)
    best = max(best, bid["deadline"] - cursor)
    return best - bid["minutes"]


def assess(outages: list[tuple[str, int, int]]) -> list[dict]:
    """outages: (component, start minute, duration)."""
    rows = []
    for bid in BIDS:
        windows = [(s, s + d) for c, s, d in outages if bid_uses(bid, c)]
        spare = slack(bid, windows)
        hit = any(s < bid["deadline"] and e > bid["ready"] for s, e in windows)
        status = "missed" if spare < 0 else "tight" if hit and spare < TIGHT else "ok"
        rows.append({
            "id": bid["id"], "name": bid["name"], "ready": clock(bid["ready"]), "deadline": clock(bid["deadline"]),
            "run_minutes": bid["minutes"], "overlaps": hit, "spare": spare, "status": status,
        })
    return rows


def safe_start(outages: list[tuple[str, int, int]]) -> int | None:
    """Earliest start, same day and no earlier than asked, at which every bid stays ok."""
    if not outages:
        return None
    asked = min(s for _, s, _ in outages)
    for start in range(asked, DAY, STEP):
        moved = [(c, start + (s - asked), d) for c, s, d in outages]
        if all(s + d <= DAY for _, s, d in moved) and all(r["status"] == "ok" for r in assess(moved)):
            return start
    return None


def read_plan(plan: dict) -> tuple[list[dict], list[str]]:
    """Map a `terraform show -json` plan to components. Anything not mapped is returned for hand review."""
    changes, unknown = [], []
    items = plan.get("resource_changes")
    if not isinstance(items, list):
        raise TypeError("Expected the JSON from `terraform show -json`, with a resource_changes list.")
    for item in items:
        try:
            address, rtype = str(item["address"]), str(item["type"])
            actions = [str(a) for a in item["change"]["actions"]]
        except (KeyError, TypeError) as exc:
            raise ValueError("Each resource change needs address, type and change.actions.") from exc
        if set(actions) <= {"no-op", "read"}:
            continue
        match = next((r for r in RESOURCE_TYPES if rtype.startswith(r[0])), None)
        if rtype == "helm_release":
            release = next((v for k, v in HELM_RELEASES.items() if k in address), None)
            match = (rtype, *release) if release else None
        if match is None:
            unknown.append(address)
            continue
        _, component, update, replace = match
        destructive = "delete" in actions
        changes.append({
            "address": address, "component": component, "action": " then ".join(actions),
            "minutes": replace if destructive else update, "destructive": destructive,
        })
    return changes, unknown


def plan_outages(changes: list[dict], start: int) -> list[tuple[str, int, int]]:
    """Resources in one apply run side by side, so each component is down for its slowest resource."""
    longest: dict[str, int] = {}
    for change in changes:
        longest[change["component"]] = max(longest.get(change["component"], 0), change["minutes"])
    return [(component, start, minutes) for component, minutes in longest.items()]


def verdict(rows: list[dict], unknown: list[str]) -> str:
    if any(r["status"] == "missed" for r in rows):
        return "block"
    if unknown or any(r["status"] == "tight" for r in rows):
        return "review"
    return "ship"


def misses_per_failure(component: str, minutes: int) -> float:
    """Average bids missed when the failure can start at any quarter hour of the day."""
    starts = range(0, DAY, STEP)
    missed = sum(r["status"] == "missed" for s in starts for r in assess([(component, s, minutes)]))
    return missed / len(starts)


def score(item: dict) -> dict:
    component = item["component"]
    # Nothing calls GitHub during a bid run; its risk is that a broken pipeline cannot be fixed.
    target = "dagster" if component == "github" else component
    removed = item["per_year"] * (
        misses_per_failure(target, item["before"]) - misses_per_failure(target, item["after"])
    )
    if component == "github":
        removed *= 0.25
    return {**item, "removed": round(removed, 2), "per_week": round(removed / item["weeks"], 3)}


def quarter_plan(weeks: int) -> dict:
    ranked = sorted((score(i) for i in BACKLOG), key=lambda i: (-i["per_week"], i["weeks"]))
    chosen, deferred, left = [], [], weeks
    for item in ranked:
        if item["weeks"] <= left:
            chosen.append(item)
            left -= item["weeks"]
        else:
            deferred.append(item)
    lines = [f"Infrastructure plan for the quarter ({weeks} engineer weeks)", "", "Doing, in this order:"]
    lines += [
        f"{n}. {i['name']} ({i['weeks']} weeks). About {i['removed']:.2f} fewer missed bids a year. "
        f"Cost: {i['tradeoff']}" for n, i in enumerate(chosen, 1)
    ] or ["Nothing fits in this much time."]
    lines += ["", "Not doing this quarter:"]
    lines += [
        f"- {i['name']} ({i['weeks']} weeks). About {i['removed']:.2f} fewer missed bids a year." for i in deferred
    ] or ["- Nothing is deferred."]
    return {"chosen": chosen, "deferred": deferred, "unused_weeks": left, "memo": "\n".join(lines)}
