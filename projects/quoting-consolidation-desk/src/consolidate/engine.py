"""Replay past quotes through the unified platform and judge what is safe to retire."""

from __future__ import annotations

from .data import HANDOFF_LABELS, HOURLY_RATE, JOBS, MATERIALS, PRODUCTS, RULES, Job, Product, Rule

REDIRECT_LIMIT = 0.02


def applies(rule: Rule, job: Job) -> bool:
    return {
        "ti-wear": lambda: job.material == "titanium",
        "tight-tol": lambda: job.tolerance_um <= 25,
        "min-lot": lambda: job.quantity < 5,
        "thick": lambda: job.thickness_mm > 6,
        "repeat": lambda: job.quantity >= 100,
        "nylon-dry": lambda: job.material == "nylon",
        "m-rev": lambda: True,
        "a-rev": lambda: True,
        "m-itar": lambda: job.export_controlled,
        "s-cert": lambda: job.material_cert,
    }[rule.key]()


def price(job: Job, rules: list[Rule]) -> float:
    total = (MATERIALS[job.material] * job.weight_kg + HOURLY_RATE * job.machine_hours) * job.quantity
    active = [r for r in rules if r.kind == "price" and applies(r, job)]
    for r in active:
        total *= r.factor
    return round(total + sum(r.add for r in active), 2)


def replay(product: Product, captured: set[str]) -> dict:
    rules = [r for r in RULES if r.product == product.key]
    moved = [r for r in rules if r.key in captured]
    jobs = [j for j in JOBS if j.product == product.key]
    rows = []
    quoted = gap = 0.0
    lost_flags = 0
    for job in jobs:
        legacy, unified = price(job, rules), price(job, moved)
        dropped = [r.field for r in rules if r.kind == "handoff" and r.key not in captured and applies(r, job)]
        quoted += legacy
        diff = round(unified - legacy, 2)
        gap += abs(diff)
        lost_flags += "export_controlled" in dropped
        if abs(diff) >= 0.01 or dropped:
            causes = [r.key for r in rules if r.key not in captured and applies(r, job)]
            rows.append({
                "job": job.number, "material": job.material, "quantity": job.quantity,
                "legacy": legacy, "unified": unified, "difference": diff,
                "dropped": [HANDOFF_LABELS[f] for f in dropped], "causes": causes,
            })
    missing = [r for r in rules if r.key not in captured]
    dropped_any = any(row["dropped"] for row in rows)
    share = gap / quoted
    if not rows:
        verdict, reason = "retire", f"All {len(jobs)} past quotes match and every field reaches the factory."
    elif not dropped_any and share <= REDIRECT_LIMIT:
        verdict = "redirect"
        reason = (f"Every field reaches the factory and prices differ by {share:.1%} of value. "
                  "Send new quotes to the platform; keep the old system readable.")
    else:
        parts = []
        if any(row["difference"] for row in rows):
            parts.append(f"prices differ by {share:.1%} of value")
        if dropped_any:
            parts.append("the factory would lose data it gets today")
        if lost_flags:
            parts.append(f"{lost_flags} export-controlled jobs would arrive unmarked")
        verdict, reason = "keep", "Keep running: " + "; ".join(parts) + "."
    days_left = sum(r.days for r in missing)
    days_all = sum(r.days for r in rules)
    return {
        "key": product.key, "name": product.name, "what": product.what, "age_years": product.age_years,
        "team": product.team, "verdict": verdict, "reason": reason,
        "quotes": len(jobs), "mismatched": len(rows), "price_gap": round(gap, 2),
        "unmarked_export_jobs": lost_flags,
        "estimate": {
            "team_days": product.team_estimate_days,
            "rules_days": days_all,
            "remaining_days": days_left,
            "short_by": max(0, days_all - product.team_estimate_days),
            "unwritten_days": sum(r.days for r in rules if not r.written_down),
        },
        "rows": rows,
        "rules": [
            {
                "key": r.key, "kind": r.kind, "title": r.title, "detail": r.detail, "source": r.source,
                "written_down": r.written_down, "days": r.days, "captured": r.key in captured,
                "jobs_affected": sum(applies(r, j) for j in jobs),
            }
            for r in rules
        ],
    }


def evidence_note(result: dict) -> str:
    estimate = result["estimate"]
    note = f"{result['name']}: {result['verdict'].upper()}. {result['reason']}"
    open_rules = [r["title"].lower() for r in result["rules"] if not r["captured"]]
    if open_rules:
        note += f" Still to move: {', '.join(open_rules)} ({estimate['remaining_days']} days)."
    if estimate["short_by"]:
        note += (f" The {result['team']} team estimated {estimate['team_days']} days; the rules found in the code "
                 f"add up to {estimate['rules_days']}. Ask where the other {estimate['short_by']} are.")
    return note


def portfolio(captured: set[str]) -> dict:
    results = [replay(p, captured) for p in PRODUCTS]
    for r in results:
        r["note"] = evidence_note(r)
    return {
        "products": results,
        "totals": {
            "quotes": sum(r["quotes"] for r in results),
            "mismatched": sum(r["mismatched"] for r in results),
            "price_gap": round(sum(r["price_gap"] for r in results), 2),
            "unmarked_export_jobs": sum(r["unmarked_export_jobs"] for r in results),
            "retirable": sum(r["verdict"] == "retire" for r in results),
        },
    }
