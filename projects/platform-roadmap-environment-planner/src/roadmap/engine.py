"""Derive the plan from the facts; check() recomputes and rejects any plan that does not hold."""

from __future__ import annotations

from roadmap.domain import BY_ID, ENV_LABEL, ENVS, INITIATIVES, RAMP, capacity

Rejected = type("Rejected", (Exception,), {})
INTEGRATION = 0.2


def decision(i: dict) -> str:
    if i["teams"] <= 1 and not i["differentiator"]:
        return "leave to product team"
    if i["buy_cost"] is not None and not i["differentiator"] and i["buy_cost"] < i["effort"] * 0.6:
        return "buy"
    return "build"


def env_status(i: dict, env: str, s: dict) -> dict:
    if env == "govcloud":
        if i["gov_extra"] is None and i["gov_why"]:
            return {"status": "hold", "why": i["gov_why"]}
        if i["gov_why"]:
            return {"status": "ship with a variant", "why": i["gov_why"]}
    if env == "single_tenant" and i["st_window"]:
        return {"status": "ship in customer windows", "why": "schema or config change; each customer upgrades on their own window"}
    return {"status": "ship", "why": ""}


def cost(i: dict, s: dict) -> float:
    d = decision(i)
    if d == "leave to product team":
        return 0.0
    base = INTEGRATION + (i["buy_cost"] or 0) if d == "buy" else i["effort"]
    if s["govcloud"] and i["gov_extra"]:
        base += i["gov_extra"]
    return round(base, 2)


def blocked(i: dict, s: dict) -> bool:
    return bool(s["govcloud"] and i["gov_extra"] is None and i["gov_why"])


def score(i: dict) -> float:
    value = i["pull"] * 2 + i["toil"] / 5 + i["reliab"] * 3
    return round(value / max(i["effort"], 0.5), 2)


def _order(ids: list[str]) -> list[str]:
    out: list[str] = []
    def visit(x: str) -> None:
        if x in out:
            return
        for d in BY_ID[x]["deps"]:
            visit(d)
        out.append(x)
    for x in ids:
        visit(x)
    return out


def plan(s: dict) -> dict:
    cap = capacity(s)
    ranked = sorted(INITIATIVES, key=lambda i: -score(i))
    picked: list[str] = []
    spent = 0.0
    rows = []
    for i in ranked:
        d = decision(i)
        row = {"id": i["id"], "name": i["name"], "kind": i["kind"], "decision": d, "score": score(i), "cost": cost(i, s)}
        if d == "leave to product team":
            row.update(outcome="leave", note="One product team uses it and it is not a differentiator. Handed back with the template, not staffed.")
        elif blocked(i, s):
            row.update(outcome="off the roadmap", note=f"No path into the government cloud: {i['gov_why']}.")
        else:
            need = [x for x in _order([i["id"]]) if x not in picked]
            add = sum(cost(BY_ID[x], s) for x in need)
            if spent + add <= cap + 1e-9 and not any(blocked(BY_ID[x], s) for x in need):
                picked.extend(need)
                spent += add
                row.update(outcome="in", note="Fits capacity." + (f" Pulls in {', '.join(need[:-1])}." if len(need) > 1 else ""))
            else:
                row.update(outcome="next quarter", note=f"Needs {add:.2f} engineer-quarters; {max(cap - spent, 0):.2f} left.")
        rows.append(row)
    order = _order(picked)
    matrix = {x: {e: env_status(BY_ID[x], e, s) for e in ENVS} for x in order}
    return {"scenario": s["id"], "capacity": cap, "spent": round(spent, 2), "headroom": round(cap - spent, 2),
            "order": order, "rows": rows, "matrix": matrix, "env_labels": ENV_LABEL,
            "team": team_note(s, spent, cap)}


def team_note(s: dict, spent: float, cap: float) -> list[str]:
    notes = []
    if s["new"]:
        notes.append(f"{s['new']} engineer(s) count for {int(RAMP * 100)}% this quarter. Pair each with a senior owner and give them a golden-path service first; do not hand them the deploy pipeline.")
    if s["oncall_load"] > 1:
        notes.append("On-call tax is doubled. Name the top two paging causes and put their fixes on the roadmap before new work, or hold the line on reliability targets in the exec update.")
    left = cap - spent
    if left < 0.25:
        notes.append("The team is fully committed. Any new ask displaces something above; say what in the exec update.")
    else:
        notes.append(f"{left:.2f} engineer-quarters unallocated: keep it as slack for incidents and the first quarter of a new hire's ramp.")
    return notes


def check(s: dict, picks: list[str]) -> dict:
    cap = capacity(s)
    seen: list[str] = []
    spent = 0.0
    for x in picks:
        if x not in BY_ID:
            raise Rejected(f"unknown initiative {x!r}")
        i = BY_ID[x]
        if decision(i) == "leave to product team":
            raise Rejected(f"'{i['name']}' belongs to a product team; staffing it here takes capacity from shared work.")
        if blocked(i, s):
            raise Rejected(f"'{i['name']}' has no path into the government cloud ({i['gov_why']}), and this quarter commits to it.")
        for d in i["deps"]:
            if d not in seen:
                raise Rejected(f"'{i['name']}' depends on '{BY_ID[d]['name']}', which is not built earlier in the plan.")
        seen.append(x)
        spent += cost(i, s)
    if spent > cap + 1e-9:
        raise Rejected(f"The plan costs {spent:.2f} engineer-quarters; the team has {cap:.2f} after on-call and ramp.")
    return {"spent": round(spent, 2), "capacity": cap}
