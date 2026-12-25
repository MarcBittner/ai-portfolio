"""Fit a release's work into two engineering groups, each splitting its days between
reliability and new features, dependencies respected. No model here."""
from __future__ import annotations

WEEKS = 6
FOCUS_DAYS = 4

# id, title, group, kind, days, needs, goal
TASKS = [
    ("R1", "Gateway accepts both broker versions during rollout", "Software", "reliability", 8, [], "Upgrades without an outage"),
    ("R2", "Drain a host: stop new sessions, wait, then patch", "Platform", "reliability", 10, [], "Upgrades without an outage"),
    ("R3", "Alert when spare desktop capacity falls under one host", "Platform", "reliability", 5, [], "Upgrades without an outage"),
    ("R4", "Broker restarts without ending running sessions", "Software", "reliability", 12, [], "Upgrades without an outage"),
    ("R5", "Restore the broker database from backup, rehearsed", "Platform", "reliability", 6, [], "Customers trust the service"),
    ("F1", "Sign in with the customer's own identity provider (OIDC)", "Software", "feature", 14, [], "Larger customers can buy it"),
    ("F2", "Session audit export for compliance review", "Software", "feature", 9, ["F1"], "Larger customers can buy it"),
    ("F3", "Run overflow desktops in the cloud", "Platform", "feature", 18, ["R2"], "Room to grow past the racks"),
    ("F4", "Desktop templates defined in Terraform and Ansible", "Platform", "feature", 8, [], "Room to grow past the racks"),
    ("F5", "Analyst picks the exit region per session", "Software", "feature", 11, ["R1"], "Analysts work faster"),
]


def plan(platform: int = 2, software: int = 2, reliability: int = 50) -> dict:
    capacity = {"Platform": platform * FOCUS_DAYS * WEEKS, "Software": software * FOCUS_DAYS * WEEKS}
    used = {g: {"reliability": 0, "feature": 0} for g in capacity}
    placed, slipped = [], []
    chosen: set[str] = set()

    def take(task, limit):
        tid, title, group, kind, days, needs, goal = task
        g = used[group]
        if any(n not in chosen for n in needs):
            return False
        if g["reliability"] + g["feature"] + days > capacity[group] or g[kind] + days > limit:
            return False
        g[kind] += days
        chosen.add(tid)
        return True

    share = {g: capacity[g] * reliability / 100 for g in capacity}
    for task in TASKS:
        if task[3] == "reliability":
            take(task, share[task[2]])
    for task in TASKS:
        if task[3] == "feature":
            take(task, capacity[task[2]] - share[task[2]])
    for tid, title, group, kind, days, needs, goal in TASKS:
        row = {"id": tid, "title": title, "group": group, "kind": kind, "days": days, "needs": needs, "goal": goal}
        if tid in chosen:
            placed.append(row)
            continue
        missing = [n for n in needs if n not in chosen]
        limit = share[group] if kind == "reliability" else capacity[group] - share[group]
        left = int(limit - used[group][kind])
        name = "reliability" if kind == "reliability" else "new feature"
        row["why"] = f"waits for {', '.join(missing)}" if missing else f"needs {days} days, {group} has {left} left for {name} work"
        slipped.append(row)

    groups = [{"group": g, "capacity": capacity[g], **used[g], "free": capacity[g] - sum(used[g].values())}
              for g in capacity]
    pairs = [f"{t['id']} ({t['group']}) builds on {n}" for t in placed for n in t["needs"]
             if next(x[2] for x in TASKS if x[0] == n) != t["group"]]
    return {"weeks": WEEKS, "placed": placed, "slipped": slipped, "groups": groups, "pairing": pairs}
