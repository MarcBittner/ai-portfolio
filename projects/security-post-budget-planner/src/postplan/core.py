"""Post coverage and budget rules. All figures are made up."""

WEEKS = 365 / 7
STRAIGHT_HOURS = 2080
ROLES = {"officer": "Officer", "lead": "Lead officer", "supervisor": "Supervisor"}

# id, name, role, hours a day, days a week, people at once, staffed by
CURRENT = [
    ("lobby", "Main lobby desk", "officer", 24, 7, 1, "inhouse"),
    ("ed", "Emergency department", "officer", 24, 7, 2, "inhouse"),
    ("patrol", "Campus patrol", "officer", 24, 7, 2, "inhouse"),
    ("dispatch", "Dispatch and cameras", "officer", 24, 7, 1, "inhouse"),
    ("dock", "Loading dock", "officer", 12, 6, 1, "contract"),
    ("shift", "Shift supervisor", "supervisor", 24, 7, 1, "inhouse"),
]
NEW_SITE = [
    ("new-entry", "New building: entrance", "officer", 16, 7, 1, "inhouse"),
    ("new-patrol", "New building: patrol and parking", "officer", 24, 7, 1, "inhouse"),
    ("new-lead", "New building: site lead", "lead", 16, 7, 1, "inhouse"),
]
SETTINGS = {
    "wage_officer": 27.0, "wage_lead": 31.0, "wage_supervisor": 40.0,
    "benefits_pct": 32.0, "contract_rate": 44.0, "overtime_tax_pct": 12.0,
    "leave_hours": 136, "sick_hours": 48, "training_hours": 40,
    "have_officer": 29, "have_lead": 0, "have_supervisor": 5,
    "budget": 2_800_000,
}
FATIGUE_HOURS = 8.0
SPAN_LIMIT = 12


def as_posts(rows):
    keys = ("id", "name", "role", "hours", "days", "people", "by")
    return [dict(zip(keys, row, strict=True)) for row in rows]


def post_hours(post):
    return post["hours"] * post["days"] * post["people"] * WEEKS


def hours_per_person(s):
    return STRAIGHT_HOURS - s["leave_hours"] - s["sick_hours"] - s["training_hours"]


def plan(posts, settings):
    s = {**SETTINGS, **settings}
    worked = hours_per_person(s)
    loaded = {r: s[f"wage_{r}"] * (1 + s["benefits_pct"] / 100) for r in ROLES}
    rows = []
    for p in posts:
        hours = post_hours(p)
        fte = hours / worked
        inhouse = fte * STRAIGHT_HOURS * loaded[p["role"]]
        contract = hours * s["contract_rate"]
        rows.append({**p, "annual_hours": round(hours), "fte": round(fte, 2),
                     "cost": round(inhouse if p["by"] == "inhouse" else contract),
                     "cost_inhouse": round(inhouse), "cost_contract": round(contract)})
    roles = []
    for role, label in ROLES.items():
        hours = sum(post_hours(p) for p in posts if p["role"] == role and p["by"] == "inhouse")
        need, have = hours / worked, s[f"have_{role}"]
        gap = max(0.0, need - have)
        gap_hours = gap * worked
        extra_week = gap_hours / have / 52 if have else 0.0
        roles.append({
            "role": role, "label": label, "need": round(need, 1), "have": have, "hire": round(gap, 1),
            "gap_hours": round(gap_hours),
            "gap_hire": round(gap * STRAIGHT_HOURS * loaded[role]),
            "gap_overtime": round(gap_hours * s[f"wage_{role}"] * 1.5 * (1 + s["overtime_tax_pct"] / 100)),
            "gap_contract": round(gap_hours * s["contract_rate"]),
            "extra_hours_week": round(extra_week, 1),
            "overtime_possible": gap == 0 or (have > 0 and extra_week <= FATIGUE_HOURS),
        })
    cost = sum(r["cost"] for r in rows)
    officers = sum(x["need"] for x in roles if x["role"] != "supervisor")
    supervisors = next(x["need"] for x in roles if x["role"] == "supervisor")
    span = officers / supervisors if supervisors else None
    warnings = []
    for x in roles:
        if x["hire"] and not x["overtime_possible"]:
            warnings.append(
                f"{x['label']}: overtime cannot close the gap of {x['hire']} people. "
                + (f"It would take {x['extra_hours_week']} extra hours a week from each person."
                   if x["have"] else "Nobody holds this role today."))
    if officers and (span is None or span > SPAN_LIMIT):
        warnings.append("No supervisor post is planned." if span is None else
                        f"{span:.1f} officers for each supervisor, over the limit of {SPAN_LIMIT}.")
    return {"posts": rows, "roles": roles, "cost": cost, "budget": s["budget"], "over": cost - s["budget"],
            "fte": round(sum(x["need"] for x in roles), 1), "hire": round(sum(x["hire"] for x in roles), 1),
            "worked_hours": worked, "relief": round(STRAIGHT_HOURS / worked, 3),
            "span": None if span is None else round(span, 1), "warnings": warnings}


def money(n):
    return f"${n:,.0f}"


def request_text(posts, settings):
    now = plan(posts, settings)
    base = plan([p for p in posts if not p["id"].startswith("new-")], settings)
    added = now["cost"] - base["cost"]
    lines = ["Security staffing request (sample data)", ""]
    lines.append(f"The plan needs {now['fte']} full-time people of our own and costs {money(now['cost'])} a year.")
    if added:
        lines.append(f"The new building adds {money(added)} of that and {round(now['fte'] - base['fte'], 1)} people.")
    over = now["over"]
    lines.append(f"Approved budget: {money(now['budget'])}. " + (
        f"Short by {money(over)}." if over > 0 else f"Under by {money(-over)}."))
    hires = [f"{x['hire']} {x['label'].lower()}" for x in now["roles"] if x["hire"]]
    if hires:
        lines.append("To hire: " + ", ".join(hires) + " (full-time equivalents).")
        total = {k: sum(x[k] for x in now["roles"]) for k in ("gap_hire", "gap_overtime", "gap_contract")}
        lines.append(f"Covering that gap for a year: hire {money(total['gap_hire'])}, "
                     f"overtime {money(total['gap_overtime'])}, contract {money(total['gap_contract'])}.")
    if now["warnings"]:
        lines += ["", "Risks:"] + [f"- {w}" for w in now["warnings"]]
    lines += ["", f"Basis: {now['worked_hours']} worked hours per person a year after leave, sick time and training."]
    return "\n".join(lines)
