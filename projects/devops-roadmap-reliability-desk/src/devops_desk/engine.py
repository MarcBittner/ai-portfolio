"""Derive the quarter plan from the facts; check() recomputes and rejects any plan that does not hold."""

from __future__ import annotations

from devops_desk.domain import BY_ID, DISCIPLINE_LABEL, DISCIPLINES, ENV_LABEL, ENVS, INITIATIVES, RAMP, capacity

Rejected = type("Rejected", (Exception,), {})
INTEGRATION = 0.2

REQUIRE_WHY = {
    "audit-evidence": "the audit commitment requires the compliance evidence pipeline this quarter",
    "restore-drills": "the disaster-recovery commitment requires tested restores this quarter",
    "alert-tuning": "the incident quarter puts the paging fixes first",
}


def decision(i: dict) -> str:
    if i["teams"] <= 1 and not i["differentiator"]:
        return "leave to product team"
    if i["buy_cost"] is not None and not i["differentiator"] and i["buy_cost"] < i["effort"] * 0.6:
        return "buy"
    return "build"


def env_status(i: dict, env: str, s: dict) -> dict:
    if env == "prod" and i["prod_gate"]:
        return {"status": "ship with a gate", "why": i["prod_gate"]}
    if env == "dr":
        if i["dr_why"] and i["dr_extra"] is None:
            if s["dr_commitment"]:
                return {"status": "hold", "why": i["dr_why"]}
            return {"status": "not ready", "why": i["dr_why"]}
        if i["dr_why"] and i["dr_extra"] is not None:
            return {"status": "ship with a DR variant", "why": i["dr_why"]}
    return {"status": "ship", "why": ""}


def cost(i: dict, s: dict) -> float:
    d = decision(i)
    if d == "leave to product team":
        return 0.0
    base = INTEGRATION + (i["buy_cost"] or 0) if d == "buy" else i["effort"]
    if s["dr_commitment"] and i["dr_extra"]:
        base += i["dr_extra"]
    return round(base, 2)


def blocked(i: dict, s: dict) -> bool:
    return bool(s["dr_commitment"] and i["dr_why"] and i["dr_extra"] is None)


def score(i: dict) -> float:
    value = i["toil"] / 6 + i["reliability"] * 2 + i["security"] * 2.5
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
    strategic = cap["strategic"]
    ranked = sorted(INITIATIVES, key=lambda i: (-score(i), i["id"]))
    picked: list[str] = []
    notes: dict[str, str] = {}
    spent = 0.0

    def need_for(x: str) -> list[str]:
        return [y for y in _order([x]) if y not in picked]

    def try_add(x: str, note: str) -> tuple[bool, float]:
        nonlocal spent
        i = BY_ID[x]
        if decision(i) == "leave to product team" or blocked(i, s):
            return False, 0.0
        need = need_for(x)
        add = sum(cost(BY_ID[y], s) for y in need)
        if any(blocked(BY_ID[y], s) for y in need) or spent + add > strategic + 1e-9:
            return False, add
        for y in need:
            picked.append(y)
            notes[y] = note if y == x else f"Pulled in as a dependency of {BY_ID[x]['name']}."
        spent += add
        return True, add

    # 1. Commitments that must be in this quarter come first, with their dependencies.
    for req in s["requires"]:
        if req not in picked:
            try_add(req, f"Committed this quarter: {REQUIRE_WHY.get(req, 'required by the quarter')}.")

    # 2. Each discipline the manager owns gets at least one funded initiative.
    for d in DISCIPLINES:
        if any(BY_ID[x]["discipline"] == d for x in picked):
            continue
        for i in ranked:
            if i["discipline"] != d or i["id"] in picked or decision(i) == "leave to product team" or blocked(i, s):
                continue
            ok, _ = try_add(i["id"], f"Discipline floor: {DISCIPLINE_LABEL[d]} gets a funded initiative this quarter.")
            if ok:
                break

    # 3. Fill the rest of the strategic capacity by value per engineer-quarter.
    for i in ranked:
        if i["id"] in picked or decision(i) == "leave to product team" or blocked(i, s):
            continue
        try_add(i["id"], "Fits capacity.")

    rows = []
    for i in ranked:
        d = decision(i)
        c = cost(i, s)
        row = {"id": i["id"], "name": i["name"], "discipline": i["discipline"], "kind": i["kind"], "decision": d, "score": score(i), "cost": c, "strategy": i["strategy"]}
        if d == "leave to product team":
            row.update(outcome="leave", note="One product team uses it and it is not a differentiator. Handed back with the template, not staffed.")
        elif blocked(i, s):
            row.update(outcome="off the roadmap", note=f"No path into disaster recovery: {i['dr_why']}.")
        elif i["id"] in picked:
            row.update(outcome="in", note=notes.get(i["id"], "Fits capacity."))
        else:
            need = need_for(i["id"])
            add = sum(cost(BY_ID[y], s) for y in need)
            row.update(outcome="next quarter", note=f"Needs {add:.2f} engineer-quarters; {max(strategic - spent, 0):.2f} left.")
        rows.append(row)

    order = _order(picked)
    matrix = {x: {e: env_status(BY_ID[x], e, s) for e in ENVS} for x in order}
    discipline_split = {
        d: {
            "count": sum(1 for x in order if BY_ID[x]["discipline"] == d),
            "spend": round(sum(cost(BY_ID[x], s) for x in order if BY_ID[x]["discipline"] == d), 2),
        }
        for d in DISCIPLINES
    }
    strategy_spend = round(sum(cost(BY_ID[x], s) for x in order if BY_ID[x]["strategy"]), 2)
    ops_hygiene_spend = round(sum(cost(BY_ID[x], s) for x in order if not BY_ID[x]["strategy"]), 2)
    return {
        "scenario": s["id"],
        "capacity": cap,
        "spent": round(spent, 2),
        "headroom": round(strategic - spent, 2),
        "order": order,
        "rows": rows,
        "matrix": matrix,
        "env_labels": ENV_LABEL,
        "discipline_labels": DISCIPLINE_LABEL,
        "discipline_split": discipline_split,
        "strategy_split": {"strategic": strategy_spend, "operational": ops_hygiene_spend},
        "required": list(s["requires"]),
        "team": team_note(s, spent, strategic),
    }


def team_note(s: dict, spent: float, strategic: float) -> list[str]:
    notes = []
    if s["new"]:
        notes.append(f"{s['new']} engineer(s) count for {int(RAMP * 100)}% this quarter. Pair each with a senior owner and give them a golden-path service first; do not hand them the database failover.")
    if s["oncall_load"] > 1:
        notes.append("On-call tax is doubled. Name the top two paging causes and put their fixes on the roadmap before new work, or say in the operating brief which reliability target slips.")
    if s["audit_commitment"]:
        notes.append("Audit evidence automation is committed. Its IAM dependency must ship first; any access review it depends on cannot slip.")
    if s["dr_commitment"]:
        notes.append("The disaster-recovery commitment removes anything with no path into the DR environment and adds a variant cost everywhere the DR region needs its own copy.")
    left = strategic - spent
    if left < 0.25:
        notes.append("The strategic capacity is fully committed. Any new ask displaces something above; say what in the operating brief.")
    else:
        notes.append(f"{left:.2f} engineer-quarters unallocated: keep it as slack for incidents and the first quarter of a new hire's ramp.")
    return notes


def check(s: dict, picks: list[str]) -> dict:
    cap = capacity(s)["strategic"]
    seen: list[str] = []
    spent = 0.0
    for x in picks:
        if x not in BY_ID:
            raise Rejected(f"unknown initiative {x!r}")
        i = BY_ID[x]
        if decision(i) == "leave to product team":
            raise Rejected(f"'{i['name']}' belongs to a product team; staffing it here takes capacity from shared work.")
        if blocked(i, s):
            raise Rejected(f"'{i['name']}' has no path into disaster recovery ({i['dr_why']}), and this quarter commits to DR readiness.")
        for d in i["deps"]:
            if d not in seen:
                raise Rejected(f"'{i['name']}' depends on '{BY_ID[d]['name']}', which is not built earlier in the plan.")
        seen.append(x)
        spent += cost(i, s)
    for req in s["requires"]:
        if req not in seen:
            raise Rejected(f"'{BY_ID[req]['name']}' is required this quarter: {REQUIRE_WHY.get(req, 'required by the quarter')}.")
    if not seen:
        raise Rejected("The plan funds nothing this quarter.")
    if spent > cap + 1e-9:
        raise Rejected(f"The plan costs {spent:.2f} engineer-quarters; the team has {cap:.2f} strategic engineer-quarters after on-call and the operations reserve.")
    counts = {d: sum(1 for x in seen if BY_ID[x]["discipline"] == d) for d in DISCIPLINES}
    missing = [d for d in DISCIPLINES if counts[d] == 0]
    if missing:
        raise Rejected("No " + " or ".join(DISCIPLINE_LABEL[d] for d in missing) + " initiative is funded this quarter; you own all three disciplines.")
    return {"spent": round(spent, 2), "capacity": cap, "discipline_split": counts}
