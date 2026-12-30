import csv
import datetime as dt
import io

from . import data

IDS = [m[0] for m in data.MILESTONES]
DEFECT_IDS = [d[0] for d in data.DEFECTS]
SIGNOFF_IDS = [s[0] for s in data.SIGNOFFS]


def date_of(day: int) -> str:
    weeks, rest = divmod(day, 5)
    return (data.START + dt.timedelta(weeks=weeks, days=rest)).strftime("%a %d %b %Y")


def schedule(slips: dict, applied: list) -> dict:
    links = {m[0]: list(m[6]) for m in data.MILESTONES}
    days = {m[0]: m[5] for m in data.MILESTONES}
    for key in applied:
        rec = data.RECOVERIES[key]
        if "shorten" in rec:
            mid, saved = rec["shorten"]
            days[mid] -= saved
        else:
            mid, gone = rec["unlink"]
            links[mid] = [w for w in links[mid] if w != gone] + [rec["after"]]
    out = {}
    for mid, stream, name, owner, earliest, _, _, vendor in data.MILESTONES:
        start = max([earliest] + [out[w]["end"] for w in links[mid]])
        slip = slips.get(mid, 0)
        out[mid] = {
            "id": mid, "stream": stream, "name": name, "owner": owner, "vendor": vendor,
            "waits_on": links[mid], "start": start, "days": days[mid], "slip": slip,
            "end": start + days[mid] + slip,
        }
    return out


def critical_path(plan: dict) -> list:
    path, mid = [], "pilot"
    while mid:
        path.append(mid)
        waits = plan[mid]["waits_on"]
        last = max(waits, key=lambda w: plan[w]["end"], default=None)
        mid = last if last and plan[last]["end"] == plan[mid]["start"] else None
    return path[::-1]


def assess(slips: dict | None = None, applied: list | None = None, closed: list | None = None,
           signed: list | None = None) -> dict:
    slips = {**data.KNOWN_SLIPS, **(slips or {})}
    applied = [r for r in data.RECOVERIES if r in (applied or [])]
    closed = set(closed or [])
    signed = set(data.SIGNED_AT_START) | set(signed or [])
    plan = schedule(slips, applied)
    path = critical_path(plan)
    go_day = plan["pilot"]["end"]
    late = go_day - data.PILOT_PROMISE
    for m in plan.values():
        m["critical"] = m["id"] in path
        m["finish"] = date_of(m["end"] - 1)

    open_defects = [d for d in data.DEFECTS if d[0] not in closed]
    critical_open = [d for d in open_defects if d[1] == "critical"]
    major_open = [d for d in open_defects if d[1] == "major"]
    # Each closed defect unblocks the test cases it was failing.
    passed = data.UAT_PASSED + sum({"critical": 6, "major": 3, "minor": 1}[d[1]] for d in data.DEFECTS if d[0] in closed)
    rate = round(100 * min(passed, data.UAT_TOTAL) / data.UAT_TOTAL, 1)
    missing = [s for s in data.SIGNOFFS if s[0] not in signed]

    gates = [
        {"name": "No open critical defect", "ok": not critical_open,
         "detail": f"{len(critical_open)} open" + (": " + ", ".join(d[0] for d in critical_open) if critical_open else "")},
        {"name": f"At least {data.UAT_NEEDED}% of acceptance tests pass", "ok": rate >= data.UAT_NEEDED,
         "detail": f"{min(passed, data.UAT_TOTAL)} of {data.UAT_TOTAL} ({rate}%)"},
        {"name": "All business sign-offs", "ok": not missing,
         "detail": "all in" if not missing else "waiting: " + ", ".join(s[0] for s in missing)},
        {"name": f"Pilot date holds ({date_of(data.PILOT_PROMISE)})", "ok": late <= 0,
         "detail": "on time" if late <= 0 else f"{late} working days late"},
    ]
    failed = [g for g in gates if not g["ok"]]
    verdict = "GO" if not failed else "NO-GO"
    colour = "green" if not failed else ("red" if late > 5 or critical_open else "amber")

    options = []
    for key, rec in data.RECOVERIES.items():
        if key in applied:
            options.append({"id": key, "name": rec["name"], "cost": rec["cost"], "applied": True,
                            "saves": schedule(slips, [a for a in applied if a != key])["pilot"]["end"] - go_day})
        else:
            options.append({"id": key, "name": rec["name"], "cost": rec["cost"], "applied": False,
                            "saves": go_day - schedule(slips, applied + [key])["pilot"]["end"]})
    options.sort(key=lambda o: -o["saves"])

    vendors = [{"name": m["owner"], "item": m["name"], "committed": date_of(m["end"] - m["slip"] - 1),
                "forecast": m["finish"], "slip": m["slip"], "critical": m["critical"]}
               for m in plan.values() if m["vendor"]]
    waves = [{"name": n, "stores": s, "date": date_of(go_day - 1 + after)} for n, s, after in data.WAVES]

    result = {
        "today": date_of(data.TODAY), "promise": date_of(data.PILOT_PROMISE - 1), "go_date": date_of(go_day - 1),
        "late": late, "verdict": verdict, "colour": colour, "gates": gates,
        "milestones": list(plan.values()), "path": path, "options": options, "vendors": vendors, "waves": waves,
        "defects": [{"id": i, "severity": s, "area": a, "text": t, "closed": i in closed} for i, s, a, t in data.DEFECTS],
        "signoffs": [{"id": i, "text": t, "signed": i in signed} for i, t in data.SIGNOFFS],
    }
    result["gates"][3]["name"] = f"Pilot date holds ({result['promise']})"
    result["report"] = report(result, plan, critical_open, major_open, missing)
    result["decisions"] = [o["name"] + f" (saves {o['saves']} working days; {o['cost'].lower()})"
                           for o in options if o["applied"]]
    return result


def report(r: dict, plan: dict, critical_open: list, major_open: list, missing: list) -> str:
    lines = [
        f"Store rollout status, {r['today']}: {r['colour'].upper()} / {r['verdict']}",
        f"Pilot forecast {r['go_date']}, promised {r['promise']}"
        + (f" ({r['late']} working days late)." if r["late"] > 0 else " (holds)."),
        "Critical path: " + " > ".join(plan[m]["name"] for m in r["path"]) + ".",
        "",
        "Risks and blockers",
    ]
    for v in r["vendors"]:
        if v["slip"]:
            effect = "on the critical path" if v["critical"] else "absorbed by float today"
            lines.append(f"- {v['name']}: {v['item']} slipped {v['slip']} working days; {effect}.")
    lines += [f"- {d[0]} (critical, {d[2]}): {d[3]}." for d in critical_open]
    if major_open:
        lines.append(f"- {len(major_open)} major defects open.")
    if len(lines) == 5:
        lines.append("- None open.")
    lines += ["", "Decisions needed"]
    asks = [f"- Sign-off from {s[0]}: {s[1].lower()}." for s in missing]
    best = next((o for o in r["options"] if not o["applied"] and o["saves"] > 0), None)
    if r["late"] > 0 and best:
        asks.append(f"- Approve: {best['name'].lower()} (saves {best['saves']} working days; {best['cost'].lower()}).")
    elif r["late"] > 0:
        asks.append(f"- Move the pilot to {r['go_date']}: no listed recovery saves more time.")
    return "\n".join(lines + (asks or ["- None."]))


def plan_csv(r: dict) -> str:
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["workstream", "milestone", "owner", "waits_on", "forecast_finish", "slip_days", "critical_path"])
    for m in r["milestones"]:
        w.writerow([m["stream"], m["name"], m["owner"], " ".join(m["waits_on"]), m["finish"], m["slip"],
                    "yes" if m["critical"] else "no"])
    return out.getvalue()
