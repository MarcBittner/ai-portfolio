"""All verdicts and numbers are computed here. No model output reaches them."""

import math

from rrdesk import data, notes


def pain(a: dict) -> list[str]:
    out = []
    if a["cfr"] > 15:
        out.append(f"{a['cfr']}% of changes fail (bar: 15%)")
    if a["lead"] > 7:
        out.append(f"{a['lead']} days from commit to production (bar: 7)")
    if a["inc"] >= 4:
        out.append(f"{a['inc']} incidents last quarter (bar: under 4)")
    return out


def decide(a: dict) -> dict:
    readings = [{"note": n, **notes.by_rules(n)} for n in a["notes"]]
    labels = {r["label"] for r in readings}
    hurt = pain(a)
    if "structural" in labels and len(hurt) >= 2:
        call, why = "rebuild", "The design cannot do what is needed and the delivery numbers show it."
    elif hurt:
        call, why = "refactor", "The numbers are bad but nothing shows the design itself is the limit."
    elif "waste" in labels:
        call, why = "trim", "Delivery is healthy. Cut the unused capacity; do not rewrite."
    else:
        call, why = "leave", "Delivery is healthy. A wish to rewrite is not evidence."
    cost = {"rebuild": a["rebuild"], "refactor": a["refactor"], "trim": 1, "leave": 0}[call]
    saving = 0 if call == "leave" else round(a["cloud"] * a["save"] * 12)
    return {**{k: a[k] for k in ("id", "name", "stack", "cfr", "lead", "inc", "cloud", "soc2")},
            "call": call, "why": why, "pain": hurt, "readings": readings,
            "cost_eq": cost, "saving_k_year": saving}


def schedule(rows: list[dict], engineers: int, share: float) -> tuple[list[dict], float]:
    """One stream of platform work: audit gaps first, then the worst pain per engineer-quarter."""
    per_quarter = engineers * share
    items = []
    for r in rows:
        for gap in r["soc2"]:
            items.append({"area": r["id"], "kind": "SOC 2 fix", "title": gap, "eq": data.SOC2_FIX_EQ})
    work = [r for r in rows if r["cost_eq"]]
    work.sort(key=lambda r: (-(len(r["pain"]) / r["cost_eq"]), r["id"]))
    for r in work:
        items.append({"area": r["id"], "kind": r["call"], "title": r["name"], "eq": r["cost_eq"]})
    used = 0.0
    for it in items:
        it["start_q"] = math.floor(used / per_quarter) + 1
        used = math.fsum([used, it["eq"]])
        it["end_q"] = math.ceil(used / per_quarter - 1e-9)
    return items, used


def plan(engineers: int = data.ENGINEERS, share: float = data.PLATFORM_SHARE) -> dict:
    rows = [decide(a) for a in data.AREAS]
    items, total = schedule(rows, engineers, share)
    quarters = max(i["end_q"] for i in items)
    late = [i for i in items if i["kind"] == "SOC 2 fix" and i["end_q"] > data.AUDIT_QUARTER]
    blockers = []
    if late:
        blockers.append(f"{len(late)} SOC 2 fix(es) would finish after the audit at the end of quarter {data.AUDIT_QUARTER}")
    if quarters > 12:
        blockers.append(f"the work runs to quarter {quarters}, past the three-year plan")
    first_rebuild = next((i for i in items if i["kind"] == "rebuild"), None)
    second_team = None
    if len([r for r in rows if r["call"] == "rebuild"]) >= 2:
        second_team = ("Add a second platform team before the second rebuild starts: two rebuilds on one "
                       "team means one of them stalls.")
    cloud_year = sum(r["cloud"] for r in rows) * 12
    saving = sum(r["saving_k_year"] for r in rows)
    return {
        "engineers": engineers, "platform_share": share,
        "platform_engineers": round(engineers * share, 1),
        "areas": rows, "roadmap": items, "quarters": quarters, "total_eq": round(total, 1),
        "blockers": blockers, "approved": not blockers,
        "budget": {"people_k_year": engineers * data.LOADED_COST_K, "cloud_k_year": cloud_year,
                   "cloud_saving_k_year": saving,
                   "plan_cost_k": round(total * data.LOADED_COST_K / 4)},
        "second_team": second_team,
        "first_rebuild_q": first_rebuild["start_q"] if first_rebuild else None,
    }


def memo_facts(p: dict) -> str:
    names = {c: [r["name"] for r in p["areas"] if r["call"] == c] for c in ("rebuild", "refactor", "trim", "leave")}
    b = p["budget"]
    parts = [f"Rebuild: {', '.join(names['rebuild'])}.",
             f"Refactor: {', '.join(names['refactor'])}.",
             f"Cut unused capacity only: {', '.join(names['trim'] + names['leave'])}.",
             f"{p['platform_engineers']:g} of {p['engineers']} engineers do this work, finishing in quarter {p['quarters']}.",
             f"The work costs ${b['plan_cost_k']}k in engineer time and lowers the cloud bill by ${b['cloud_saving_k_year']}k a year."]
    if p["blockers"]:
        parts.append("The plan cannot be approved: " + "; ".join(p["blockers"]) + ".")
    else:
        parts.append(f"All SOC 2 fixes finish before the audit in quarter {data.AUDIT_QUARTER}.")
    return " ".join(parts)
