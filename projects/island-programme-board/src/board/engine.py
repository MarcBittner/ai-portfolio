"""One plan per country from a shared playbook, in whole weeks from the programme start. All figures are invented."""

from __future__ import annotations

import math
from datetime import date, timedelta


def _t(name, stream, weeks, after=(), team="Country team", gate=False, pays=0):
    return {"name": name, "stream": stream, "weeks": weeks, "after": list(after), "team": team, "gate": gate, "pays": pays}


# Listed so that every task comes after the ones it depends on.
TASKS = {
    "mob": _t("Mobilise and agree the plan", "Governance", 2, pays=10),
    "dsa": _t("Data-sharing agreement signed", "Governance", 4, ["mob"], "Regional legal", True),
    "site": _t("Prepare the in-country compute site", "Infrastructure", 6, ["mob"]),
    "compute": _t("Install compute and connectivity", "Infrastructure", 5, ["site"], "Regional platform engineers", pays=20),
    "secrev": _t("Security review passed", "Governance", 3, ["compute"], "Regional security", True),
    "scan": _t("Digitise paper records", "Data", 18, ["dsa"]),
    "platform": _t("Stand up the national data platform", "Data", 6, ["compute", "secrev"], "Regional platform engineers"),
    "load": _t("Load and quality-check records", "Data", 4, ["scan", "platform"], pays=25),
    "app": _t("Build the first citizen service", "Applications", 8, ["platform"]),
    "train": _t("Train government IT team and first users", "Applications", 4, ["app"]),
    "govsign": _t("Governance sign-off", "Governance", 2, ["load", "app"], "Regional legal", True),
    "golive": _t("Go live", "Applications", 1, ["govsign", "train"], pays=30),
    "handover": _t("Government team takes over running it", "Applications", 6, ["golive"], pays=15),
}

COUNTRIES = [
    {"id": "verrin", "name": "Isle Verrin", "start": date(2027, 2, 1), "records_m": 1.2, "value": 4_200_000},
    {"id": "calder", "name": "Port Calder", "start": date(2027, 4, 5), "records_m": 0.8, "value": 3_100_000},
    {"id": "sandoway", "name": "Sandoway", "start": date(2027, 6, 7), "records_m": 2.0, "value": 5_400_000},
]

WEEKLY_COST = 65_000
PAY_DAYS = 30
MAX_SLIP = 26

OPTIONS = {
    "scan2": {"label": "Add a second scanning shift (digitising takes 30% fewer weeks)", "cost": 140_000},
    "synth": {"label": "Start the citizen service on made-up test data before the platform is ready", "cost": 60_000},
    "early_train": {"label": "Train government staff while the service is still being built", "cost": 25_000},
}


def schedule(records_m: float, slips: dict[str, int], taken: set[str]) -> dict[str, dict]:
    weeks = {k: t["weeks"] for k, t in TASKS.items()}
    after = {k: list(t["after"]) for k, t in TASKS.items()}
    weeks["scan"] = max(6, round(18 * (0.5 + 0.5 * records_m / 1.2)))
    if "scan2" in taken:
        weeks["scan"] = math.ceil(weeks["scan"] * 0.7)
    if "synth" in taken:
        after["app"] = ["compute"]
    if "early_train" in taken:
        after["train"] = ["platform"]
    for k, n in slips.items():
        weeks[k] += n
    out: dict[str, dict] = {}
    for k in TASKS:
        start = max((out[d]["end"] for d in after[k]), default=0)
        out[k] = {"start": start, "end": start + weeks[k]}
    last = max(v["end"] for v in out.values())
    for k in reversed(TASKS):
        late_end = min((out[n]["late_start"] for n in TASKS if k in after[n]), default=out["golive"]["end"] if k != "handover" else last)
        out[k]["late_start"] = late_end - weeks[k]
        out[k]["spare"] = out[k]["late_start"] - out[k]["start"]
    return out


def quarter(d: date) -> str:
    return f"{d.year} Q{(d.month - 1) // 3 + 1}"


def _invoices(c: dict, s: dict) -> list[dict]:
    out = []
    for k, t in TASKS.items():
        if t["pays"]:
            due = c["start"] + timedelta(weeks=s[k]["end"], days=PAY_DAYS)
            amount = c["value"] * t["pays"] // 100
            out.append({"task": k, "name": t["name"], "amount": amount, "due": due.isoformat(), "quarter": quarter(due)})
    return out


def _country(c: dict, slips: dict[str, int], wanted: list[str]) -> dict:
    taken = {a for a in wanted if a in OPTIONS}
    day = lambda w: (c["start"] + timedelta(weeks=w)).isoformat()  # noqa: E731
    base = schedule(c["records_m"], {}, set())
    now = schedule(c["records_m"], slips, taken)
    options = []
    for k, o in OPTIONS.items():
        without, with_it = schedule(c["records_m"], slips, taken - {k}), schedule(c["records_m"], slips, taken | {k})
        won = without["golive"]["end"] - with_it["golive"]["end"]
        if won > 0 or k in taken:
            options.append({"id": k, **o, "weeks_won": won, "taken": k in taken})
    tasks = [
        {"id": k, "name": t["name"], "stream": t["stream"], "team": t["team"], "gate": t["gate"], "slip": slips.get(k, 0),
         "start": now[k]["start"], "end": now[k]["end"], "spare": now[k]["spare"], "starts": day(now[k]["start"]),
         "ends": day(now[k]["end"]), "latest_end": day(now[k]["end"] + now[k]["spare"])}
        for k, t in TASKS.items()
    ]
    invoices, planned = _invoices(c, now), {i["task"]: i for i in _invoices(c, base)}
    moved = [{**i, "was": planned[i["task"]]["quarter"]} for i in invoices if i["quarter"] != planned[i["task"]]["quarter"]]
    total = max(v["end"] for v in now.values())
    base_total = max(v["end"] for v in base.values())
    cost = sum(OPTIONS[k]["cost"] for k in taken)
    return {
        "id": c["id"], "name": c["name"], "value": c["value"], "records_m": c["records_m"], "start": c["start"].isoformat(),
        "go_live": day(now["golive"]["end"]), "planned_go_live": day(base["golive"]["end"]),
        "weeks_late": now["golive"]["end"] - base["golive"]["end"], "weeks": total,
        "margin": c["value"] - WEEKLY_COST * total - cost, "planned_margin": c["value"] - WEEKLY_COST * base_total,
        "tasks": tasks, "invoices": invoices, "moved_invoices": moved, "options": options,
    }


def _clashes(countries: list[dict]) -> list[dict]:
    booked: dict[tuple[str, date], set[str]] = {}
    for c in countries:
        first = date.fromisoformat(c["start"])
        for t in c["tasks"]:
            if t["team"] != "Country team":
                for w in range(t["start"], t["end"]):
                    monday = first + timedelta(weeks=w)
                    booked.setdefault((t["team"], monday - timedelta(days=monday.weekday())), set()).add(c["name"])
    out: dict[tuple[str, str], list[date]] = {}
    for (team, week), names in sorted(booked.items()):
        if len(names) > 1:
            out.setdefault((team, " and ".join(sorted(names))), []).append(week)
    return [{"team": team, "countries": names, "weeks": len(w), "from": w[0].isoformat()} for (team, names), w in out.items()]


def portfolio(slips: dict, actions: dict, new_country: dict | None = None) -> dict:
    listed = list(COUNTRIES)
    if new_country:
        listed.append({"id": "new", "name": "New country", **new_country})
    countries = [_country(c, slips.get(c["id"], {}), actions.get(c["id"], [])) for c in listed]
    quarters: dict[str, int] = {}
    for c in countries:
        for i in c["invoices"]:
            quarters[i["quarter"]] = quarters.get(i["quarter"], 0) + i["amount"]
    return {
        "countries": countries,
        "quarters": [{"quarter": q, "amount": quarters[q]} for q in sorted(quarters)],
        "value": sum(c["value"] for c in countries),
        "margin": sum(c["margin"] for c in countries),
        "planned_margin": sum(c["planned_margin"] for c in countries),
        "clashes": _clashes(countries),
    }


def nice(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"{d.day} {d:%b %Y}"


def note(p: dict) -> str:
    lines = ["STEERING NOTE (all data made up)", ""]
    decisions = []
    for c in p["countries"]:
        state = f"{c['weeks_late']} weeks late" if c["weeks_late"] > 0 else "on plan"
        if c["weeks_late"] < 0:
            state = f"{-c['weeks_late']} weeks early"
        lines.append(f"{c['name']}: {state}. Go-live {nice(c['go_live'])} (planned {nice(c['planned_go_live'])}).")
        lines += [f"  Cause: the step '{t['name']}' is running {t['slip']} weeks over." for t in c["tasks"] if t["slip"]]
        for o in c["options"]:
            if o["taken"]:
                lines.append(f"  Recovery in the plan: {o['label']} (cost ${o['cost']:,}, wins {o['weeks_won']} weeks).")
        lines += [f"  Invoice '{i['name']}' ${i['amount']:,} moves from {i['was']} to {i['quarter']}." for i in c["moved_invoices"]]
        if c["margin"] != c["planned_margin"]:
            lines.append(f"  Margin ${c['margin']:,} (planned ${c['planned_margin']:,}).")
        gate = next(t for t in c["tasks"] if t["gate"])
        lines.append(f"  First approval: {gate['name']}, needed by {nice(gate['latest_end'])} to hold the go-live date.")
        open_options = [o for o in c["options"] if not o["taken"]]
        if c["weeks_late"] > 0 and open_options:
            best = max(open_options, key=lambda o: (o["weeks_won"], -o["cost"]))
            decisions.append(f"{c['name']}: approve '{best['label']}' for ${best['cost']:,} to win back {best['weeks_won']} weeks?")
        elif c["weeks_late"] > 0:
            decisions.append(f"{c['name']}: accept go-live on {nice(c['go_live'])} and tell the ministry.")
    lines += ["", "Decision needed:"] + ([f"- {d}" for d in decisions] or ["- None this month."])
    return "\n".join(lines) + "\n"
