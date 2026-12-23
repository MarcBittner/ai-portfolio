"""Schedule the remaining work, price it, and compare ways to respond to a slip."""

from datetime import date, timedelta

from . import data


def workday(start: date, offset: int) -> date:
    weeks, rest = divmod(offset, 5)
    day = start + timedelta(weeks=weeks)
    while rest:
        day += timedelta(days=1)
        if day.weekday() < 5:
            rest -= 1
    return day


def offset_of(day: date) -> int:
    n = 0
    while workday(data.TODAY, n) < day:
        n += 1
    return n


def schedule(slip: int = 0, deferred: tuple = (), second_env: bool = False) -> list[dict]:
    """Place each task, in priority order, at the first day its inputs, a person and a test environment are free."""
    free = {role: [0] * n for role, n in data.CAPACITY.items()}
    if second_env:
        free["environment"].append(data.SECOND_ENV_READY)
    ext_end = offset_of(data.EXTERNAL["due"]) + slip
    ends = {data.EXTERNAL["id"]: ext_end}
    reasons = {data.EXTERNAL["id"]: data.EXTERNAL["name"]}
    out = []
    order = sorted(data.TASKS, key=lambda t: t["id"] in deferred or t["release"] == "R3")
    for task in order:
        release = "R3" if task["id"] in deferred else task["release"]
        waits = [d for d in task["after"] if not (d in deferred and release != "R3")]
        ready = max((ends[d] for d in waits), default=0)
        blocker = max(waits, key=lambda d: ends[d]) if ready else None
        role = task["role"]
        seat = min(range(len(free[role])), key=lambda i: max(free[role][i], ready))
        start = max(free[role][seat], ready)
        why = reasons[blocker] if blocker and start == ready else (f"a free {role}" if start else "")
        env = None
        if task["env"]:
            env = min(range(len(free["environment"])), key=lambda i: max(free["environment"][i], start))
            if free["environment"][env] > start:
                start, why = free["environment"][env], "a free test environment"
        end = start + task["days"]
        free[role][seat] = end
        if env is not None:
            free["environment"][env] = end
        ends[task["id"]] = end
        reasons[task["id"]] = task["name"]
        out.append({
            **{k: task[k] for k in ("id", "workstream", "name", "role", "days")},
            "release": release, "start": start, "end": end,
            "starts": workday(data.TODAY, start).isoformat(),
            "ends": workday(data.TODAY, end - 1).isoformat(),
            "waiting_on": why,
        })
    return out


def releases(tasks: list[dict]) -> list[dict]:
    out = []
    for rel in data.RELEASES:
        finish = max(t["end"] for t in tasks if t["release"] == rel["id"])
        forecast = workday(data.TODAY, finish - 1)
        late = finish - (offset_of(rel["target"]) + 1)
        out.append({
            "id": rel["id"], "name": rel["name"], "target": rel["target"].isoformat(),
            "forecast": forecast.isoformat(), "days_late": max(0, late), "slack_days": max(0, -late),
        })
    return out


def finance(tasks: list[dict], second_env: bool = False) -> dict:
    labour = sum(t["days"] * data.DAY_COST[t["role"]] for t in tasks)
    weeks = -(-max(t["end"] for t in tasks if t["release"] != "R3") // 5)
    etc = labour + data.SECOND_ENV_COST * second_env + weeks * data.FINANCE["program_team_per_week"]
    eac = data.FINANCE["actual"] + etc
    fee = data.FINANCE["fee"]
    return {
        "fee": fee, "budget": data.FINANCE["budget"], "actual": data.FINANCE["actual"],
        "etc": etc, "eac": eac, "over_budget": eac - data.FINANCE["budget"],
        "margin_pct": round(100 * (fee - eac) / fee, 1),
    }


def options(slip: int) -> list[dict]:
    optional = tuple(t["id"] for t in data.TASKS if t["optional"] is not None)
    impact = " ".join(t["optional"] for t in data.TASKS if t["optional"])
    late = releases(schedule(slip))[1]["days_late"]

    def build(key, title, users, deferred=(), second_env=False):
        tasks = schedule(slip, deferred, second_env)
        r2, money = releases(tasks)[1], finance(tasks, second_env)
        return {
            "id": key, "title": title, "users": users, "forecast": r2["forecast"], "days_late": r2["days_late"],
            "eac": money["eac"], "margin_pct": money["margin_pct"],
            "deferred": list(deferred), "second_env": second_env,
        }

    out = [
        build("move", "Keep full scope and move the date" if late else "Keep the plan", "Users get everything."),
        build("narrow", "Narrow Release 2", impact, deferred=optional),
        build("env", "Add a second test environment", "Users get everything. The client has to provide the environment.",
              second_env=True),
    ]
    on_time = [o for o in out if o["days_late"] == 0]
    if not late:
        pick = out[0]
    elif on_time:
        pick = max(on_time, key=lambda o: o["margin_pct"])
    else:
        pick = min(out, key=lambda o: (o["days_late"], -o["margin_pct"]))
    for o in out:
        o["recommended"] = o is pick
    return out


def client_update(rels: list[dict], money: dict, slip: int, chosen: dict | None, ready: dict) -> str:
    def long(iso):
        d = date.fromisoformat(iso)
        return f"{d.day} {d:%B}"

    lines = [f"Program update, week of {long(data.TODAY.isoformat())}", ""]
    if slip:
        lines.append(f"{data.EXTERNAL['name']} is {slip} working days later than planned.")
    for r in rels:
        state = f"{r['days_late']} working days after" if r["days_late"] else "on or before"
        gate = ready[r["id"]]
        lines.append(f"{r['name']}: forecast {long(r['forecast'])}, {state} the {long(r['target'])} target. "
                     f"Launch checks open: {len(gate['open'])}.")
    lines.append(f"Forecast cost at completion: ${money['eac']:,} against a ${money['budget']:,} budget.")
    lines.append("")
    if chosen:
        lines.append(f"Decision recorded: {chosen['title']}. {chosen['users']}")
    elif any(r["days_late"] for r in rels):
        best = next(o for o in options(slip) if o["recommended"])
        lines.append(f"Decision needed from the client product owner. We recommend: {best['title']}. "
                     f"{best['users']}")
    else:
        lines.append("No decision needed this week.")
    return "\n".join(lines)


def plan(slip: int = 0, option: str | None = None, checked: tuple = ()) -> dict:
    opts = options(slip)
    chosen = next((o for o in opts if o["id"] == option), None)
    second_env = bool(chosen and chosen["second_env"])
    tasks = schedule(slip, tuple(chosen["deferred"]) if chosen else (), second_env)
    rels, money = releases(tasks), finance(tasks, second_env)
    ready = {}
    for r in rels:
        items = [{"id": f"{r['id']}.{k}", "label": v, "done": f"{r['id']}.{k}" in checked}
                 for k, v in data.CHECKS[r["id"]]]
        open_items = [i["label"] for i in items if not i["done"]]
        if r["days_late"]:
            verdict = "Not ready: forecast misses the target date"
        elif open_items:
            verdict = f"Not ready: {len(open_items)} launch check{'s' if len(open_items) > 1 else ''} open"
        else:
            verdict = "Ready to decide: go"
        ready[r["id"]] = {"items": items, "open": open_items, "verdict": verdict}
    ext = data.EXTERNAL
    return {
        "today": data.TODAY.isoformat(),
        "workstreams": data.WORKSTREAMS,
        "external": {"name": ext["name"], "owner": ext["owner"], "due": ext["due"].isoformat(), "slip": slip,
                     "arrives": workday(data.TODAY, offset_of(ext["due"]) + slip).isoformat()},
        "tasks": tasks, "releases": rels, "finance": money, "options": opts,
        "chosen": chosen["id"] if chosen else None, "readiness": ready,
        "update": client_update(rels, money, slip, chosen, ready),
    }
