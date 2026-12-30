from . import data

ORDER = list(data.PRIMITIVES)


def run(steps, req):
    """One request through a list of steps: what happens to the person's money, and who had to sign."""
    status, rate, after, signs = "paid", None, None, set()
    for s in steps:
        p, cfg = s["primitive"], s["set"]
        if p == "complete" and not req["complete"]:
            status = "returned"
        elif p == "duplicate" and req["duplicate_of"]:
            status = "refused"
        elif p == "grant" and req["fund"] == "grant" and not req["in_grant"]:
            status = "refused"
        elif p == "deadline" and req["days_late"] > cfg["days"] and status == "paid":
            status = "held"
        elif p == "rate":
            rate = cfg[req["group"]]
        elif p == "overtime" and req["group"] == "classified":
            after = cfg["after"]
        if s["source"] and p in ("site", "budget", "grant"):
            signs.add(p)
    pay = 0.0
    if status == "paid" and rate is not None:
        extra = max(0, req["hours"] - after) if after is not None else 0
        pay = rate * (req["hours"] + 0.5 * extra)
    elif status == "paid":
        status = "no rate"
    for s in steps:
        if s["primitive"] == "cabinet" and s["source"] and pay > s["set"]["over"]:
            signs.add("cabinet")
    return {"status": status, "pay": round(pay, 2), "signs": tuple(sorted(signs))}


def _differs(a, b):
    return a != b


def effect(district, index, reqs):
    steps = data.PROCESSES[district]
    without = steps[:index] + steps[index + 1:]
    return sum(_differs(run(steps, r), run(without, r)) for r in reqs)


def classify(reqs):
    """Label every step of every district. A missing citation alone never makes a step droppable."""
    out = []
    for d, steps in data.PROCESSES.items():
        for i, s in enumerate(steps):
            n = effect(d, i, reqs)
            kind = "required" if s["source"] else "unwritten" if n else "cruft"
            out.append({"key": f"{d}:{s['primitive']}", "district": d, "primitive": s["primitive"], "name": s["name"], "source": s["source"], "set": s["set"], "effect": n, "kind": kind})
    return out


def merged(district, dropped):
    return sorted((s for s in data.PROCESSES[district] if f"{district}:{s['primitive']}" not in dropped), key=lambda s: ORDER.index(s["primitive"]))


def replay(dropped, reqs):
    """Every district's requests through its own process and through the shared template; list what changed."""
    totals = {"requests": 0, "changed": 0, "money": 0, "not_paid": 0, "short": 0.0, "over": 0.0, "signature": 0}
    by_district, examples = {}, []
    for d in data.DISTRICTS:
        before_steps, after_steps, changed = data.PROCESSES[d], merged(d, dropped), 0
        for r in reqs:
            a, b = run(before_steps, r), run(after_steps, r)
            totals["requests"] += 1
            if not _differs(a, b):
                continue
            changed += 1
            money = a["pay"] != b["pay"] or a["status"] != b["status"]
            totals["money"] += money
            totals["not_paid"] += a["pay"] > 0 and b["pay"] == 0
            totals["short"] += max(0.0, a["pay"] - b["pay"])
            totals["over"] += max(0.0, b["pay"] - a["pay"])
            totals["signature"] += a["signs"] != b["signs"]
            if money and len(examples) < 6:
                examples.append({"district": data.DISTRICTS[d], "id": r["id"], "group": r["group"], "hours": r["hours"], "before": f"{a['status']} ${a['pay']:,.2f}", "after": f"{b['status']} ${b['pay']:,.2f}"})
        totals["changed"] += changed
        by_district[data.DISTRICTS[d]] = changed
    totals["short"], totals["over"] = round(totals["short"], 2), round(totals["over"], 2)
    return {**totals, "by_district": by_district, "examples": examples}


def template(rows, dropped):
    """The shared steps: which every district has, which differ only by a setting, which are local."""
    out = []
    for p in ORDER:
        have = [r for r in rows if r["primitive"] == p and r["key"] not in dropped]
        if not have:
            continue
        settings = {tuple(sorted(r["set"].items())) for r in have}
        shape = "local" if len(have) < len(data.DISTRICTS) else "setting" if len(settings) > 1 else "same"
        out.append({"primitive": p, "label": data.PRIMITIVES[p], "shape": shape, "districts": [{"name": data.DISTRICTS[r["district"]], "set": r["set"]} for r in have]})
    return out


PROTOTYPES = [
    {"name": "Late-request warning before submit", "weeks": 10, "using": 4, "partners": 5, "paying": 3, "upkeep": 1.5},
    {"name": "Grant-coverage pre-check", "weeks": 9, "using": 2, "partners": 4, "paying": 1, "upkeep": 3.0},
    {"name": "Auto-drafted board summary", "weeks": 12, "using": 1, "partners": 5, "paying": 0, "upkeep": 4.0},
    {"name": "Overtime explainer on the pay stub", "weeks": 4, "using": 2, "partners": 3, "paying": 0, "upkeep": 0.5},
]


def decide(min_use, min_paying, max_upkeep, min_weeks=8):
    out = []
    for p in PROTOTYPES:
        use = round(100 * p["using"] / p["partners"])
        if p["weeks"] < min_weeks:
            verdict, why = "Keep in sandbox", f"only {p['weeks']} weeks of evidence, wait for {min_weeks}"
        elif use >= min_use and p["paying"] >= min_paying and p["upkeep"] <= max_upkeep:
            verdict, why = "Graduate", f"{use}% of partners use it weekly, {p['paying']} pay, upkeep {p['upkeep']} h a week"
        elif use < min_use / 2 and p["paying"] < min_paying:
            verdict, why = "Sunset", f"{use}% weekly use after {p['weeks']} weeks and {p['paying']} paying: write down what was learned and remove it"
        else:
            short = [t for t, bad in (("weekly use", use < min_use), ("paying districts", p["paying"] < min_paying), ("upkeep", p["upkeep"] > max_upkeep)) if bad]
            verdict, why = "Keep in sandbox", "short on " + " and ".join(short)
        out.append({**p, "use": use, "verdict": verdict, "why": why})
    return out
