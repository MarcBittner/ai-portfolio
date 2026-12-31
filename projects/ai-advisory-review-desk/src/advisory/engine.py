"""Written rules. No model decides anything here."""
import csv
import io

from advisory.data import CLIENTS, CONTROLS, CREDIT_PRICE

HEADER = ["use_case", "active_users", "hours_saved", "credits"]
RULES = {
    "retire": "Under 25% of seats active and under 40% of estimated hours",
    "fix": "Under 50% of seats active or under 70% of estimated hours",
    "expand": "At least 80% of seats active and the estimate met",
    "keep": "Neither of the above",
}


class Bad(ValueError):
    def __init__(self, field: str, message: str):
        super().__init__(message)
        self.field, self.message = field, message


def parse_usage(text: str, cases: list[dict]) -> dict[str, dict]:
    live = {c["id"]: c for c in cases if c["status"] == "live"}
    rows = [r for r in csv.reader(io.StringIO(text.strip())) if any(x.strip() for x in r)]
    if not rows:
        return {}
    if [x.strip().lower() for x in rows[0]] != HEADER:
        raise Bad("usage_csv", f"Line 1 must be: {','.join(HEADER)}")
    out = {}
    for n, row in enumerate(rows[1:], start=2):
        if len(row) != 4:
            raise Bad("usage_csv", f"Line {n} has {len(row)} values; 4 are needed")
        key = row[0].strip()
        if key not in live:
            raise Bad("use_case", f"Line {n}: '{key[:40]}' is not a live use case of this client")
        if key in out:
            raise Bad("use_case", f"Line {n}: '{key}' appears twice")
        values = {}
        for field, raw in zip(HEADER[1:], row[1:], strict=True):
            raw = raw.strip()
            if not raw.isascii() or not raw.isdigit() or len(raw) > 9:
                raise Bad(field, f"Line {n}: {field} must be a whole number of 0 or more")
            values[field] = int(raw)
        if values["active_users"] > live[key]["seats"]:
            raise Bad("active_users", f"Line {n}: more active users than the {live[key]['seats']} seats")
        out[key] = values
    return out


def required_controls(case: dict) -> list[str]:
    need = ["policy"]
    if case["sensitivity"] != "internal":
        need += ["dlp", "logging"]
    if case["acts"]:
        need += ["identity", "approval"]
    return need


def verdict(adoption: float, realised: float) -> str:
    if adoption < 0.25 and realised < 0.40:
        return "retire"
    if adoption < 0.50 or realised < 0.70:
        return "fix"
    if adoption >= 0.80 and realised >= 1.0:
        return "expand"
    return "keep"


def review(client: str, usage_csv: str = "", rate: int | None = None, days: int | None = None, controls: dict | None = None) -> dict:
    if client not in CLIENTS:
        raise Bad("client", "Unknown client")
    book = CLIENTS[client]
    rate = book["rate"] if rate is None else rate
    days = book["days"] if days is None else days
    cases = book["cases"]
    usage = parse_usage(usage_csv, cases)
    given = controls or {}
    unknown = set(given) - {c["id"] for c in cases}
    if unknown:
        raise Bad("controls", "Unknown use case in controls")

    def gaps(case):
        have = set(given.get(case["id"], case["controls"]))
        if have - set(CONTROLS):
            raise Bad("controls", "Unknown control")
        return [k for k in required_controls(case) if k not in have]

    live, waiting, carried = [], [], []
    for c in cases:
        if c["status"] != "live":
            continue
        u = usage.get(c["id"])
        if u is None:
            u = {"active_users": c["active"], "hours_saved": c["hours"], "credits": c["credits"]}
            if usage:
                carried.append(c["name"])
        adoption = u["active_users"] / c["seats"]
        realised = u["hours_saved"] / c["est_hours"]
        cost = c["seats"] * c["seat_price"] + u["credits"] * CREDIT_PRICE
        value = u["hours_saved"] * rate
        idle = c["seats"] - u["active_users"]
        live.append({**{k: c[k] for k in ("id", "name", "platform", "sources", "sensitivity", "seats", "est_hours")},
                     "active": u["active_users"], "hours": u["hours_saved"], "adoption": round(100 * adoption), "realised": round(100 * realised),
                     "value": round(value), "cost": round(cost), "net": round(value - cost), "idle": idle, "idle_cost": idle * c["seat_price"],
                     "credits": u["credits"], "credit_budget": c["credit_budget"],
                     "over_budget": bool(c["credit_budget"]) and u["credits"] > c["credit_budget"],
                     "verdict": verdict(adoption, realised), "gaps": gaps(c), "required": required_controls(c),
                     "have": given.get(c["id"], c["controls"])})

    estimated = sum(x["est_hours"] for x in live)
    track = sum(x["hours"] for x in live) / estimated if estimated else 1.0
    factor = min(track, 1.0)
    for c in cases:
        if c["status"] != "backlog":
            continue
        net = c["est_hours"] * factor * rate - c["monthly_cost"]
        score = max(net, 0) * (c["readiness"] / 5) / c["complexity"]
        waiting.append({**{k: c[k] for k in ("id", "name", "platform", "sources", "sensitivity", "readiness", "complexity", "days", "est_hours")},
                        "net": round(net), "score": round(score), "gaps": gaps(c), "required": required_controls(c),
                        "have": given.get(c["id"], c["controls"])})
    waiting.sort(key=lambda x: (-x["score"], x["id"]))
    left = days
    for x in waiting:
        if x["gaps"]:
            x["slot"] = "blocked"
        elif x["net"] <= 0:
            x["slot"] = "no return"
        elif x["days"] > left:
            x["slot"] = "next quarter"
        else:
            x["slot"], left = "this quarter", left - x["days"]

    totals = {
        "value": sum(x["value"] for x in live), "cost": sum(x["cost"] for x in live), "net": sum(x["net"] for x in live),
        "idle_cost": sum(x["idle_cost"] for x in live), "idle": sum(x["idle"] for x in live),
        "track": round(100 * track), "days_used": days - left, "days": days,
    }
    out = {"client": client, "name": book["name"], "rate": rate, "totals": totals, "live": live, "backlog": waiting, "carried": carried}
    out["note"] = note(out)
    return out


def note(r: dict) -> str:
    t = r["totals"]
    def names(rows):
        return ", ".join(x["name"] for x in rows) or "none"

    by = {v: [x for x in r["live"] if x["verdict"] == v] for v in RULES}
    lines = [
        f"Monthly AI review: {r['name']}",
        f"Value of hours saved ${t['value']:,} against ${t['cost']:,} spend: net ${t['net']:,} at ${r['rate']}/hour.",
        f"Hours saved are {t['track']}% of the original estimates.",
        f"Expand: {names(by['expand'])}.",
        f"Keep: {names(by['keep'])}.",
        f"Fix adoption: {names(by['fix'])}.",
        f"Retire: {names(by['retire'])}.",
        f"Unused seats: {t['idle']}, ${t['idle_cost']:,} a month to reassign or cancel.",
    ]
    over = [x for x in r["live"] if x["over_budget"]]
    lines += [f"Over credit budget: {x['name']} used {x['credits']:,} of {x['credit_budget']:,}." for x in over]
    open_live = [x for x in r["live"] if x["gaps"]]
    if open_live:
        lines.append("Live but missing controls: " + "; ".join(f"{x['name']} ({', '.join(CONTROLS[g] for g in x['gaps'])})" for x in open_live) + ".")
    lines.append(f"Work planned this quarter ({t['days_used']} of {t['days']} days): {names([x for x in r['backlog'] if x['slot'] == 'this quarter'])}.")
    lines.append(f"Blocked until controls exist: {names([x for x in r['backlog'] if x['slot'] == 'blocked'])}.")
    return "\n".join(lines)
