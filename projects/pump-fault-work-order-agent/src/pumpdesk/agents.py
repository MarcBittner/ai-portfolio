"""Five agents in a fixed order. Each one calls a tool and records what it got back."""
import math
import re
from collections import Counter

from .site import Sensor, Site, series

BASELINE_HOURS = 72
RECENT_HOURS = 12

MODES = {
    "cavitation": {
        "name": "Cavitation from a blocked suction strainer",
        "expects": {"strainer_dp": "up", "suction_pressure": "down", "vibration": "up", "bearing_temp": "steady"},
        "title": "Clean the suction strainer",
        "steps": ["Isolate, depressure and drain the strainer", "Remove and clean the basket; keep a sample",
                  "Refit, vent and confirm strainer pressure drop is back to normal"],
        "parts": ["Strainer cover gasket"],
        "permits": ["Lockout and isolation", "Line breaking permit"],
    },
    "bearing": {
        "name": "Bearing damage or lubrication loss",
        "expects": {"bearing_temp": "up", "vibration": "up", "suction_pressure": "steady", "motor_current": "steady"},
        "title": "Check lubrication and change the bearings",
        "steps": ["Check oil level and colour and take an oil sample", "Isolate and open the bearing housing",
                  "Replace bearings, refill oil and record the oil change"],
        "parts": ["Bearing set", "Bearing oil"],
        "permits": ["Lockout and isolation"],
    },
    "seal": {
        "name": "Mechanical seal or seal fitting leak",
        "expects": {"seal_pot_level": "down", "vibration": "steady", "bearing_temp": "steady"},
        "title": "Find the seal system leak",
        "steps": ["Inspect seal pot fittings and tubing for leaks", "Isolate the pump and inspect the mechanical seal",
                  "Replace the seal if worn, refill barrier fluid and log the level"],
        "parts": ["Mechanical seal kit", "Barrier fluid"],
        "permits": ["Lockout and isolation", "Vapour and hot work permit"],
    },
}
ARROWS = {"up": "rising", "down": "falling", "steady": "steady"}


def trend(sensor: Sensor) -> dict:
    values = series(sensor)
    before = sum(values[:BASELINE_HOURS]) / BASELINE_HOURS
    now = sum(values[-RECENT_HOURS:]) / RECENT_HOURS
    change = now - before
    direction = "steady" if abs(change) < 4 * sensor.noise else "up" if change > 0 else "down"
    past = (sensor.high is not None and now > sensor.high) or (sensor.low is not None and now < sensor.low)
    return {"tag": sensor.tag, "name": sensor.name, "kind": sensor.kind, "unit": sensor.unit, "asset": sensor.asset,
            "before": round(before, 2), "now": round(now, 2), "direction": direction, "past_limit": past,
            "high": sensor.high, "low": sensor.low, "values": values}


def neighbours(site: Site, asset: str) -> list[dict]:
    out = []
    for a, rel, b in site.edges:
        if asset in (a, b):
            other = b if a == asset else a
            out.append({"from": a, "relation": rel, "to": b, "tag": other, "name": site.asset(other).name})
    return out


def words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


def search(site: Site, assets: set[str], query: str, limit: int = 3) -> list[dict]:
    """BM25 over the documents attached to the asset or its neighbours in the graph."""
    docs = [d for d in site.documents if assets & set(d.assets)]
    if not docs:
        return []
    bags = [Counter(words(f"{d.title} {d.text}")) for d in docs]
    avg = sum(sum(b.values()) for b in bags) / len(bags)
    scored = []
    for d, bag in zip(docs, bags):
        score = 0.0
        for term in set(words(query)):
            df = sum(1 for b in bags if term in b)
            if not df or term not in bag:
                continue
            idf = math.log(1 + (len(bags) - df + 0.5) / (df + 0.5))
            score += idf * bag[term] * 2.5 / (bag[term] + 1.5 * (0.25 + 0.75 * sum(bag.values()) / avg))
        if score:
            scored.append((score, d))
    return [d.model_dump() for _, d in sorted(scored, key=lambda x: -x[0])[:limit]]


def rank(trends: list[dict]) -> list[dict]:
    """Score each failure mode by how many of its expected sensor patterns are present."""
    seen = {t["kind"]: t for t in sorted(trends, key=lambda t: t["direction"] != "steady")}
    out = []
    for key, mode in MODES.items():
        fits, against, missing, score, total = [], [], [], 0.0, 0.0
        moved = False
        for kind, want in mode["expects"].items():
            weight = 1.0 if want != "steady" else 0.4
            total += weight
            t = seen.get(kind)
            if t is None:
                missing.append(kind.replace("_", " "))
                continue
            text = f"{t['tag']} {t['name'].lower()} is {ARROWS[t['direction']]} ({t['before']} to {t['now']} {t['unit']})"
            if t["direction"] == want:
                score += weight
                moved = moved or want != "steady"
                fits.append(text)
            else:
                against.append(f"{text}; this cause expects it {ARROWS[want]}")
        out.append({"key": key, "name": mode["name"], "score": round(score / total, 2) if moved else 0.0,
                    "fits": fits, "against": against, "not_measured": missing})
    return sorted(out, key=lambda c: -c["score"])


def verdict(causes: list[dict]) -> str | None:
    """Name a cause only when it is well supported and clearly ahead."""
    top, second = causes[0], causes[1]
    return top["key"] if top["score"] >= 0.7 and top["score"] - second["score"] >= 0.2 else None


def work_order(site: Site, asset: str, cause: str | None, trends: list[dict], docs: list[dict]) -> dict:
    equipment = site.asset(asset)
    standby = next((a for a, rel, b in site.edges if rel == "standby_for" and b == asset), None)
    urgent = any(t["past_limit"] for t in trends)
    if cause:
        mode = MODES[cause]
        title, steps, parts, permits = mode["title"], list(mode["steps"]), mode["parts"], mode["permits"]
        priority = "P1" if urgent and not standby else "P2" if urgent else "P3"
    else:
        title = "Inspect and collect more readings before ordering parts"
        steps = ["Walk down the pump and record noise, leaks and loose bolting", "Take a vibration spectrum",
                 "Report findings and run the diagnosis again"]
        parts, permits, priority = [], [], "P3"
    if standby and cause:
        steps.insert(0, f"Start standby pump {standby} and stop {asset}")
    return {"asset": asset, "title": f"{title}: {asset} {equipment.name}", "priority": priority, "steps": steps,
            "parts": parts, "permits": permits, "standby": standby, "cites": [d["id"] for d in docs]}


def investigate(site: Site, asset: str) -> dict:
    related = neighbours(site, asset)
    assets = {asset} | {n["tag"] for n in related}
    trends = [trend(s) for s in site.sensors if s.asset in assets]
    changed = [t for t in trends if t["direction"] != "steady"]
    query = " ".join(f"{t['name']} {ARROWS[t['direction']]}" for t in changed)
    docs = search(site, assets, query)
    causes = rank(trends)
    cause = verdict(causes)
    order = work_order(site, asset, cause, trends, docs)
    trace = [
        {"agent": "Graph agent", "tool": f"neighbours({asset})",
         "result": ", ".join(f"{n['tag']} ({n['name']})" for n in related) or "no connected equipment"},
        {"agent": "Time series agent", "tool": f"trend({len(trends)} sensors, 7 days)",
         "result": "; ".join(f"{t['tag']} {ARROWS[t['direction']]}" for t in trends)},
        {"agent": "Document agent", "tool": f"search(\"{query}\")",
         "result": ", ".join(f"{d['id']} {d['title']}" for d in docs) or "nothing relevant found"},
        {"agent": "Diagnosis agent", "tool": "rank(failure modes)",
         "result": "; ".join(f"{c['name']} {round(c['score'] * 100)}%" for c in causes)},
        {"agent": "Work order agent", "tool": "draft()", "result": f"{order['priority']} {order['title']}"},
    ]
    return {"asset": asset, "name": site.asset(asset).name, "cause": cause, "causes": causes, "graph": related,
            "trends": trends, "documents": docs, "work_order": order, "trace": trace}
