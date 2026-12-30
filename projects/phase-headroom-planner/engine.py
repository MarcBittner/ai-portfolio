import math

PHASES = 3
ROOT3 = math.sqrt(3)

# key, name, unit, MW carried per MW of IT load as a function of the liquid-cooled share
SYSTEMS = (
    ("transformer", "Transformers", lambda f: facility_per_it(f) / 0.95),
    ("generator", "Generators", lambda f: facility_per_it(f)),
    ("ups", "UPS modules", lambda f: 1.0),
    ("cdu", "Coolant distribution units (CDUs)", lambda f: f),
    ("plant", "Heat rejection (dry coolers, chillers)", lambda f: 1.0),
    ("air", "Room air units", lambda f: 1.0 - f),
)
UNIT = {"transformer": "MVA", "generator": "MW", "ups": "MW", "cdu": "MW", "plant": "MW", "air": "MW"}


def facility_per_it(liquid):
    # IT, plus cooling power (15% of liquid heat, 30% of air heat), plus 7% for losses and house loads
    return 1.07 + 0.15 * liquid + 0.30 * (1 - liquid)


def sample():
    def row(size, counts, redundancy, lead):
        return {"size": size, "count": counts, "redundancy": redundancy, "lead": lead}

    return {
        "liquid": 75, "rack_kw": 132, "volts": 415, "breaker": 250, "commission": 8,
        "utility": {"mw": [12, 24, 24], "lead": 110},
        "phases": [{"it": 4, "week": 52}, {"it": 10, "week": 78}, {"it": 18, "week": 110}],
        "systems": {
            "transformer": row(3.75, [3, 5, 8], "N+1", 52),
            "generator": row(3.0, [3, 6, 9], "N+1", 60),
            "ups": row(1.5, [4, 8, 14], "N+1", 40),
            "cdu": row(1.3, [4, 6, 12], "N+1", 24),
            "plant": row(1.6, [4, 8, 13], "N+1", 36),
            "air": row(0.4, [4, 8, 13], "N+1", 20),
        },
    }


def number(value, field, low, high, whole=False):
    ok = isinstance(value, (int, float)) and not isinstance(value, bool) and low <= value <= high
    if not ok or (whole and value != int(value)):
        kind = "a whole number" if whole else "a number"
        raise ValueError(f"{field}: must be {kind} from {low} to {high}")
    return int(value) if whole else float(value)


def clean(plan):
    if not isinstance(plan, dict):
        raise ValueError("plan: must be an object")
    out = {
        "liquid": number(plan.get("liquid"), "Liquid-cooled share", 0, 100) / 100,
        "rack_kw": number(plan.get("rack_kw"), "Rack power", 1, 600),
        "volts": number(plan.get("volts"), "Rack supply volts", 200, 600),
        "breaker": number(plan.get("breaker"), "Breaker rating", 16, 1200),
        "commission": number(plan.get("commission"), "Install and commission weeks", 0, 104, True),
    }
    utility = plan.get("utility") or {}
    out["utility"] = {
        "mw": three(utility.get("mw"), "Utility MW", 0, 2000),
        "lead": number(utility.get("lead"), "Utility upgrade weeks", 0, 520, True),
    }
    phases = plan.get("phases")
    if not isinstance(phases, list) or len(phases) != PHASES:
        raise ValueError("phases: give three phases")
    out["phases"] = [
        {"it": number((p or {}).get("it"), f"Phase {i} IT load", 0.1, 1000),
         "week": number((p or {}).get("week"), f"Phase {i} target week", 1, 520, True)}
        for i, p in enumerate(phases, 1)
    ]
    out["systems"] = {}
    for key, name, _ in SYSTEMS:
        row = (plan.get("systems") or {}).get(key) or {}
        if row.get("redundancy") not in ("N+1", "2N"):
            raise ValueError(f"{name} redundancy: choose N+1 or 2N")
        out["systems"][key] = {
            "size": number(row.get("size"), f"{name} unit size", 0.05, 500),
            "count": three(row.get("count"), f"{name} count", 0, 500, True),
            "redundancy": row["redundancy"],
            "lead": number(row.get("lead"), f"{name} lead weeks", 0, 520, True),
        }
    return out


def three(values, field, low, high, whole=False):
    if not isinstance(values, list) or len(values) != PHASES:
        raise ValueError(f"{field}: give one value for each of the three phases")
    return [number(v, f"{field}, phase {i}", low, high, whole) for i, v in enumerate(values, 1)]


def surviving(count, redundancy):
    """Units still carrying load after the failure the redundancy is meant to cover."""
    return max(count - 1, 0) if redundancy == "N+1" else count // 2


def needed(load, size, redundancy):
    n = math.ceil(load / size - 1e-9)
    return n + 1 if redundancy == "N+1" else 2 * n


def rack_circuit(rack_kw, volts, breaker):
    amps = rack_kw * 1000 / (ROOT3 * volts * 0.95)
    per_side = math.ceil(amps / (0.8 * breaker) - 1e-9)
    return {"amps": round(amps), "per_side": per_side, "total": 2 * per_side,
            "load_pct": round(100 * amps / per_side / breaker)}


def analyse(plan):
    p = clean(plan)
    liquid = p["liquid"]
    phases = []
    for i, phase in enumerate(p["phases"]):
        it, week = phase["it"], phase["week"]
        rows = []
        grid = p["utility"]["mw"][i]
        draw = it * facility_per_it(liquid)
        short = draw > grid + 1e-9
        ready = p["utility"]["lead"] + p["commission"] if short else 0
        rows.append({
            "key": "utility", "name": "Utility service", "unit": "MW", "load": draw, "usable": grid,
            "max_it": grid / facility_per_it(liquid), "short": short, "add": round(max(draw - grid, 0), 2),
            "ready": ready, "order_by": week - ready if short else None,
        })
        for key, name, share in SYSTEMS:
            s = p["systems"][key]
            k = share(liquid)
            load = it * k
            count = s["count"][i]
            usable = surviving(count, s["redundancy"]) * s["size"]
            want = needed(load, s["size"], s["redundancy"]) if load > 1e-9 else 0
            add = max(want - count, 0)
            ready = s["lead"] + p["commission"] if max(want, count) else 0
            rows.append({
                "key": key, "name": name, "unit": UNIT[key], "load": load, "usable": usable,
                "max_it": usable / k if k > 1e-9 else None, "short": add > 0, "add": add,
                "count": count, "want": want, "redundancy": s["redundancy"],
                "ready": ready, "order_by": week - ready if ready else None,
            })
        limited = [r for r in rows if r["max_it"] is not None]
        bind = min(limited, key=lambda r: r["max_it"])
        slowest = max(rows, key=lambda r: r["ready"])
        for r in rows:
            r["load"], r["usable"] = round(r["load"], 2), round(r["usable"], 2)
            r["max_it"] = None if r["max_it"] is None else math.floor(r["max_it"] * 100 + 1e-6) / 100
        phases.append({
            "phase": i + 1, "it": it, "week": week, "supported": min(bind["max_it"], it),
            "limit": bind["name"], "short": [r["name"] for r in rows if r["short"]],
            "ready": slowest["ready"], "slowest": slowest["name"], "late": max(slowest["ready"] - week, 0),
            "racks": math.floor(it * 1000 / p["rack_kw"]), "rows": rows,
        })
    return {"phases": phases, "rack": rack_circuit(p["rack_kw"], p["volts"], p["breaker"]),
            "memo": memo(phases)}


def memo(phases):
    lines = []
    for p in phases:
        head = f"Phase {p['phase']}: {p['it']:g} MW of IT load wanted in week {p['week']}."
        if p["short"]:
            capacity = (f" As planned it holds {p['supported']:g} MW after one failure; {p['limit']} sets the limit."
                        f" Short: {', '.join(p['short'])}.")
        else:
            capacity = " The planned equipment holds it after one failure."
        date = (f" Earliest date is week {p['ready']}, {p['late']} weeks late, because of {p['slowest']}."
                if p["late"] else f" The date can be met; {p['slowest']} takes longest.")
        lines.append(head + capacity + date)
    return "\n".join(lines)


def failure_test(plan, phase):
    """Integrated systems test sheet: take out what the redundancy is meant to cover, one system at a time."""
    p = clean(plan)
    i = number(phase, "Phase", 1, PHASES, True) - 1
    it, liquid = p["phases"][i]["it"], p["liquid"]
    steps = []
    for key, name, share in SYSTEMS:
        s = p["systems"][key]
        load = it * share(liquid)
        count = s["count"][i]
        if load <= 1e-9:
            continue
        left = surviving(count, s["redundancy"])
        capacity = left * s["size"]
        passed = load <= capacity + 1e-9
        steps.append({
            "system": name,
            "action": "Fail one unit" if s["redundancy"] == "N+1" else "Open one whole side",
            "left": f"{left} of {count} units", "load_pct": round(100 * load / capacity) if capacity else None,
            "expected": "Load stays up" if passed else "Load is dropped or shed", "passed": passed,
        })
    return {"phase": i + 1, "steps": steps, "passed": sum(s["passed"] for s in steps)}
