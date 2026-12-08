"""Six-month demand in engineer-weeks versus capacity, and the hiring triggers that follow."""

from __future__ import annotations

from . import capacity as cap
from . import data as d
from . import uptime as up
from . import vendors as vd

DBA_SHARE = 0.30
VENDOR_WORK_WEEKS = {"engineer": 6, "negotiate": 1}


def demand(growth_pct: float) -> list[dict]:
    items = [{"id": r["id"], "title": r["remedy"], "effort": r["effort"], "skill": r["skill"], "status": r["status"], "source": "capacity: " + r["name"]}
             for r in cap.required(growth_pct)]
    for v in vd.project(growth_pct)["vendors"]:
        for lv in v["levers"]:
            items.append({"id": lv["id"], "title": lv["label"], "effort": VENDOR_WORK_WEEKS[lv["kind"]], "skill": "reliability", "status": "in_horizon",
                          "source": f"vendor: {v['name']}", "usd": lv["usd"]})
    p = up.process()
    if p["customer_detected_pct"] >= 25:
        items.append({"id": "detect", "title": "Synthetic checks and SLO alerts so monitoring finds problems first", "effort": 10, "skill": "reliability",
                      "status": "in_horizon", "source": f"incidents: {p['customer_detected']} of {p['incidents']} found by customers"})
    items += [{**w, "status": "fixed", "source": "standing work"} for w in d.OTHER_WORK]
    return items


def plan(growth_pct: float) -> dict:
    t = d.TEAM
    items = demand(growth_pct)
    capacity = round(t["engineers"] * t["weeks"] * t["focus"], 1)
    need = sum(i["effort"] for i in items)
    skill: dict[str, float] = {}
    for i in items:
        skill[i["skill"]] = skill.get(i["skill"], 0) + i["effort"]
    gap = round(need - capacity, 1)
    hires = []
    if gap > 0:
        per = t["weeks"] * t["focus"]
        hires.append({"role": "Platform engineers", "count": -(-int(gap * 10) // int(per * 10)), "why": f"{gap} engineer-weeks over capacity"})
    if skill.get("database", 0) / need >= DBA_SHARE:
        hires.insert(0, {"role": "Database administrator", "count": 1, "why": f"database work is {round(100 * skill['database'] / need)}% of demand"})
    reports = t["engineers"] + sum(h["count"] for h in hires)
    if reports > t["span_limit"] and t["managers"] == 0:
        hires.append({"role": "Engineering manager", "count": 1, "why": f"{reports} direct reports against a span of {t['span_limit']}"})
    return {"capacity": capacity, "demand": round(need, 1), "gap": gap, "load_pct": round(100 * need / capacity), "skills": {k: round(v, 1) for k, v in sorted(skill.items(), key=lambda kv: -kv[1])},
            "items": sorted(items, key=lambda i: (i["status"] != "late", i["status"] != "in_horizon", -i["effort"])), "hires": hires, "growth_pct": growth_pct}


def facts(growth_pct: float) -> list[dict]:
    p, rows = plan(growth_pct), cap.rows(growth_pct)
    first = rows[0]
    late = [r["name"] for r in rows if r["status"] == "late"]
    v = vd.project(growth_pct)
    out = [f"At {growth_pct:g} percent monthly growth the first limit reached is {first['name']} in {first['months']} months",
           (f"Limits reached before their fix can ship ({len(late)}): " + "; ".join(late)) if late else "No limit is reached before its fix can ship",
           f"Six-month demand is {p['demand']} engineer-weeks against a capacity of {p['capacity']}, which is {p['load_pct']} percent",
           "Hiring triggers: " + ("; ".join(f"{h['count']} {h['role']} ({h['why']})" for h in p["hires"]) or "none"),
           f"Gross margin moves from {v['gm_now']} to {v['gm_later']} percent without vendor action and {v['gm_after_levers']} with the levers"]
    return [{"id": f"F{n}", "text": t} for n, t in enumerate(out, 1)]


def template(growth_pct: float) -> str:
    p = plan(growth_pct)
    hire = p["hires"][0]["role"].lower() if p["hires"] else "no hire"
    return (f"Fix the earliest limit first [F1], starting with the ones that cannot ship in time [F2]. The plan needs {p['load_pct']} percent of capacity [F3]; "
            f"the first hire to open is {hire} [F4]. Vendor levers protect margin [F5].")
