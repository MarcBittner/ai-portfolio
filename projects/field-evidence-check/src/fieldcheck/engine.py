"""Is the field evidence on an asset good enough to decide on?"""

import hashlib
import json
from datetime import date

AS_OF = date(2026, 12, 1)
METHODS = {
    "instrument": "Instrument reading on site",
    "lidar": "LiDAR or survey scan",
    "photo": "Geotagged photo, reviewed",
    "statement": "Contractor statement",
    "desk": "Desk record or old inventory",
}
VISIT_COST = {"instrument": 140, "lidar": 220, "photo": 60}
SEALED = ("asset", "fact", "value", "method", "captured", "distance_m")


def rule(fact, label, unit, age, methods, op, limit, agree, tolerance=25):
    return {"fact": fact, "label": label, "unit": unit, "max_age_days": age, "methods": methods, "op": op,
            "limit": limit, "agree_within": agree, "max_distance_m": tolerance}


THEMES = {
    "pole": {
        "name": "Utility poles (wildfire cover)",
        "question": "Can the insurer renew wildfire cover on this pole?",
        "buyer": "Wildfire insurer",
        "rules": [
            rule("shell_mm", "Sound shell at groundline", "mm", 365, ["instrument"], ">=", 50, 10),
            rule("clearance_m", "Vegetation clearance", "m", 120, ["lidar", "photo"], ">=", 1.2, 0.4),
            rule("lean_deg", "Lean from vertical", "deg", 365, ["lidar", "instrument"], "<=", 5, 1.5),
        ],
    },
    "bridge": {
        "name": "Bridges (lender diligence)",
        "question": "Can the lender advance against this crossing?",
        "buyer": "Infrastructure lender",
        "rules": [
            rule("deck_rating", "Deck condition rating (0-9)", "", 730, ["instrument", "lidar"], ">=", 5, 1),
            rule("scour_m", "Scour depth at pier", "m", 365, ["instrument", "lidar"], "<=", 1.5, 0.3, 100),
            rule("section_loss", "Steel section loss at bearings", "%", 730, ["instrument"], "<=", 15, 5),
        ],
    },
    "fiber": {
        "name": "Fiber builds (as-built certification)",
        "question": "Can the grant office release payment for this segment?",
        "buyer": "Broadband grant office",
        "rules": [
            rule("depth_cm", "Burial depth", "cm", 180, ["instrument"], ">=", 60, 10),
            rule("loss_db_km", "Optical loss", "dB/km", 180, ["instrument"], "<=", 0.4, 0.05, 2000),
            rule("route_m", "Route offset from design", "m", 180, ["lidar", "photo"], "<=", 3, 1),
        ],
    },
}


def seal(record):
    body = {k: record[k] for k in SEALED}
    body["value"] = float(body["value"])
    body["distance_m"] = float(body["distance_m"])
    return hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()


def judge(r, records):
    """One rule against one asset's records: (status, why, record used)."""
    if not records:
        return "missing", "No capture on file.", None
    newest = sorted(records, key=lambda x: x["captured"], reverse=True)
    good, rejected = [], []
    for x in newest:
        age = (AS_OF - date.fromisoformat(x["captured"])).days
        if x.get("seal") != seal(x):
            rejected.append(("altered", "A record was changed after capture: its seal no longer matches."))
        elif x["method"] not in r["methods"]:
            rejected.append(("weak", f"{METHODS[x['method']]} does not count for this fact."))
        elif x["distance_m"] > r["max_distance_m"]:
            rejected.append(("off_site", f"Captured {x['distance_m']:g} m away; limit {r['max_distance_m']} m."))
        elif age > r["max_age_days"]:
            rejected.append(("stale", f"Newest usable capture is {age} days old; limit {r['max_age_days']}."))
        else:
            good.append(x)
    altered = [why for status, why in rejected if status == "altered"]
    if altered:
        return "altered", altered[0], None
    if not good:
        return rejected[0][0], rejected[0][1], None
    values = [x["value"] for x in good]
    if max(values) - min(values) > r["agree_within"]:
        return "conflict", f"Good captures disagree: {min(values):g} and {max(values):g} {r['unit']}".strip() + ".", None
    used = good[0]
    ok = used["value"] >= r["limit"] if r["op"] == ">=" else used["value"] <= r["limit"]
    why = f"{used['value']:g} {r['unit']}".strip() + f" (needs {r['op']} {r['limit']:g}), {used['captured']}."
    return ("met" if ok else "fails"), why, used


def evaluate(theme, assets, records):
    rules = THEMES[theme]["rules"]
    out = []
    for a in assets:
        checks, chain = [], ""
        for r in rules:
            status, why, used = judge(r, [x for x in records if x["asset"] == a["id"] and x["fact"] == r["fact"]])
            checks.append({"fact": r["fact"], "label": r["label"], "status": status, "why": why})
            if used:
                chain = hashlib.sha256((chain + used["seal"]).encode()).hexdigest()
        gaps = [c for c in checks if c["status"] not in ("met", "fails")]
        fails = [c for c in checks if c["status"] == "fails"]
        verdict = "not_ready" if gaps else ("decline" if fails else "support")
        plan = []
        for c in gaps:
            r = next(r for r in rules if r["fact"] == c["fact"])
            method = min(r["methods"], key=VISIT_COST.get)
            plan.append({"fact": c["fact"], "label": c["label"], "method": METHODS[method], "cost": VISIT_COST[method]})
        cost = sum(p["cost"] for p in plan)
        out.append({**a, "verdict": verdict, "checks": checks, "plan": plan, "plan_cost": cost,
                    "per_dollar": round(a["at_stake"] / cost) if cost else None,
                    "certificate": None if gaps else chain})
    blocked = [a for a in out if a["verdict"] == "not_ready"]
    return {
        "theme": theme,
        "assets": out,
        "summary": {
            "total": len(out),
            "ready": len(out) - len(blocked),
            "blocked_value": sum(a["at_stake"] for a in blocked),
            "plan_cost": sum(a["plan_cost"] for a in blocked),
        },
        "visit_order": [a["id"] for a in sorted(blocked, key=lambda a: -a["per_dollar"])],
    }
