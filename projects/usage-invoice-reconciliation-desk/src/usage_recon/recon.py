"""Invoice reconciliation. A scanner raises candidates with loose rules; a second pass checks each
against the evidence and drops look-alikes with the reason. Each real finding is priced by re-running
the billing engine with only that cause added, so findings add up to the invoice gap exactly."""
from __future__ import annotations

import re
from datetime import date, datetime

from usage_recon import billing, llm
from usage_recon.data import EVENTS, EXCEPTIONS, INVOICES, PEAKS, PLANS, TENANTS


def _by_id(i: str) -> dict:
    return next(e for e in EVENTS if e["id"] == i)


def scan() -> list[dict]:
    out = []
    groups: dict[tuple, list[dict]] = {}
    for e in EVENTS:
        groups.setdefault((e["tenant"], e["metric"], e["qty"], e["ts"][:10]), []).append(e)
    for g in groups.values():
        if len(g) > 1:
            g = sorted(g, key=lambda e: e["ts"])
            out.append({"tenant": g[0]["tenant"], "kind": "duplicate_event", "events": [e["id"] for e in g],
                        "detail": f"{g[0]['id']} and {g[1]['id']} carry the same quantity ({g[0]['qty']}) on the same day"})
    for e in EVENTS:
        if not e["ts"].endswith("+00:00"):
            out.append({"tenant": e["tenant"], "kind": "out_of_period", "events": [e["id"]],
                        "detail": f"{e['id']} is stamped {e['ts']}, not in UTC"})
    for t, info in TENANTS.items():
        if len(info["plans"]) > 1:
            out.append({"tenant": t, "kind": "proration", "events": [],
                        "detail": f"plan changed from {info['plans'][0][1]} to {info['plans'][1][1]} on {info['plans'][1][0]}"})
        day, peak = PEAKS[t]
        plan = billing.segments(t)[-1][0]
        if peak > PLANS[plan]["max_cp"]:
            out.append({"tenant": t, "kind": "entitlement_breach", "events": [],
                        "detail": f"{peak} control planes on {day} against a limit of {PLANS[plan]['max_cp']} on {plan}"})
    return out


def _gap(tenant: str) -> int:
    return INVOICES[tenant] - billing.expected(tenant)["total"]


def verify(cands: list[dict]) -> list[dict]:
    res = []
    for c in cands:
        t, base = c["tenant"], billing.clean(c["tenant"])
        c = {**c, "verdict": "verified", "why": "", "cents": None}
        k = c["kind"]
        if k == "duplicate_event":
            a, b = (_by_id(i) for i in c["events"][:2])
            if a["key"] != b["key"] or a["resource"] != b["resource"]:
                c.update(verdict="dropped", why=f"different idempotency key ({a['key']} vs {b['key']}) and resource "
                         f"({a['resource']} vs {b['resource']}): two real usages, not a redelivery")
            else:
                c["cents"] = billing.price(t, base + [b])["total"] - billing.expected(t)["total"]
                c["detail"] += f" with the same idempotency key {a['key']}: one delivery counted twice"
        elif k == "out_of_period":
            e = _by_id(c["events"][0])
            if billing.in_period(e["ts"]):
                c.update(verdict="dropped", why="offset differs but the UTC instant is inside the period")
            else:
                c["cents"] = billing.price(t, base + [e])["total"] - billing.expected(t)["total"]
                c["detail"] += f"; in UTC it is {datetime.fromisoformat(e['ts']).astimezone(billing.P0.tzinfo).isoformat()[:16]}, after period close"
        elif k == "proration":
            first = TENANTS[t]["plans"][0][1]
            c["cents"] = billing.price(t, base, plan_override=first)["total"] - billing.expected(t)["total"]
            if INVOICES[t] != billing.price(t, base, plan_override=first)["total"]:
                c.update(verdict="dropped", why="the invoice already prorates the plan change")
            else:
                c["detail"] += ": the invoice charged the old plan for the whole period"
        elif k == "entitlement_breach":
            day, peak = PEAKS[t]
            ex = EXCEPTIONS.get(t)
            if ex and ex["max_cp"] >= peak and date.fromisoformat(day) <= date.fromisoformat(ex["until"]):
                c.update(verdict="dropped", why=f"approved exception {ex['ref']} allows {ex['max_cp']} until {ex['until']}")
        res.append(c)
    return res


def run(verifier: bool = True) -> list[dict]:
    out = verify(scan())
    out = [c for c in out if c["verdict"] == "verified"] if verifier else out
    return [{**c, "id": f"F-{i}"} for i, c in enumerate(sorted(out, key=lambda c: (c["tenant"], c["kind"])), 1)]


def invoices() -> list[dict]:
    rows = []
    real = run(True)
    for t, info in TENANTS.items():
        exp = billing.expected(t)
        found = [f for f in real if f["tenant"] == t and f["cents"] is not None]
        gap = _gap(t)
        rows.append({"tenant": t, "name": info["name"], "invoiced": INVOICES[t], "expected": exp["total"],
                     "gap": gap, "explained": sum(f["cents"] for f in found), "lines": exp["lines"],
                     "usage": exp["usage"]})
    return rows


def facts_for(tenant: str) -> dict:
    row = next(r for r in invoices() if r["tenant"] == tenant)
    return {**row, "findings": [f for f in run(True) if f["tenant"] == tenant]}


def fact_text(f: dict) -> str:
    return (f"{f['name']}: invoiced {billing.dollars(f['invoiced'])}, expected {billing.dollars(f['expected'])}, "
            f"gap {billing.dollars(f['gap'])}. " + " ".join(
                f"{x['id']} {x['kind']}: {x['detail']}" + (f" ({billing.dollars(x['cents'])})" if x["cents"] is not None else "")
                for x in f["findings"]))


def numbers_in(text: str) -> set[str]:
    return {n.rstrip("0").rstrip(".") if "." in n else n for n in re.findall(r"\d+(?:\.\d+)?", text.replace(",", ""))}


def validate(text: str, f: dict) -> list[str]:
    allowed = numbers_in(fact_text(f) + f" {f['gap'] / 100:.2f} {f['invoiced'] / 100:.2f} {f['expected'] / 100:.2f}")
    allowed |= {str(abs(x["cents"]) // 100) for x in f["findings"] if x["cents"] is not None}
    allowed |= {n for n in re.findall(r"\d+", fact_text(f))}
    ids = {x["id"] for x in f["findings"]} | {i for x in f["findings"] for i in x["events"]}
    problems = []
    for m in sorted(set(re.findall(r"\b(?:F|E)-\d+\b", text)) - ids):
        problems.append(f"cites {m}, which is not part of this tenant's findings")
    bare = re.sub(r"\b(?:F|E)-\d+\b", "", text)
    for n in sorted(numbers_in(bare) - allowed):
        problems.append(f"states {n}, which is not in the computed facts")
    others = [i["name"] for t, i in TENANTS.items() if i["name"] != f["name"] and i["name"] in text]
    problems += [f"mentions another tenant: {o}" for o in others]
    problems += [f"overclaims with '{w}'" for w in ("guarantee", "definitely", "always", "never") if w in text.lower()]
    return problems


def template(f: dict) -> str:
    if not f["findings"] and not f["gap"]:
        return f"{f['name']}'s invoice of {billing.dollars(f['invoiced'])} matches the recomputed amount."
    parts = "; ".join(f"{x['id']} ({x['kind'].replace('_', ' ')}): {x['detail']}" for x in f["findings"])
    gap = f" The invoice is {billing.dollars(f['invoiced'])} against the recomputed {billing.dollars(f['expected'])}." if f["gap"] else ""
    return f"{f['name']}: {parts}.{gap}"


def explain(tenant: str, visitor: str = "") -> dict:
    f = facts_for(tenant)
    fb = template(f)
    out = llm.chat("You are a billing analyst. Explain in two plain sentences, for the customer success manager, "
                   "why this invoice differs from the recomputed amount. Use only the ids and amounts given.",
                   fact_text(f), fb, visitor, max_tokens=110)
    probs = validate(out["text"], f)
    if probs:
        out = {"text": fb, "tier": "offline", "label": "deterministic template (model draft rejected: " + probs[0] + ")"}
    return {"facts": f, "summary": out, "problems": probs}
