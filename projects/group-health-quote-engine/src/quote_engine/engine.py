"""Pricing. Decimal arithmetic, rounded to the cent per member, with the factors kept beside each figure."""
from __future__ import annotations

import hashlib
import json
from decimal import ROUND_HALF_UP, Decimal

from . import census, rules

CENT = Decimal("0.01")


def cents(x: Decimal) -> Decimal:
    return x.quantize(CENT, rounding=ROUND_HALF_UP)


def money(x: Decimal) -> str:
    return f"${cents(x):,.2f}"


def age_factor(age: int) -> tuple[str, Decimal]:
    for low, high, f in rules.AGE_BANDS:
        if low <= age <= high:
            return f"{low}-{high}", f
    raise ValueError(f"no age band for {age}")


def size_factor(enrolled: int) -> Decimal | None:
    for low, high, f in rules.GROUP_SIZE:
        if low <= enrolled <= high:
            return f
    return None


def members(e: census.Employee) -> list[tuple[str, int, bool]]:
    """(relation, age, charged). Only the oldest three children under 21 are charged."""
    out = [("employee", e.age, True)]
    if e.spouse_age is not None:
        out.append(("spouse", e.spouse_age, True))
    under_21 = 0
    for age in sorted(e.child_ages, reverse=True):
        charged = True
        if age < 21:
            under_21 += 1
            charged = under_21 <= rules.CHARGED_CHILDREN
        out.append(("child", age, charged))
    return out


def price_employee(e: census.Employee, plan_key: str, group: Decimal) -> dict:
    plan = rules.PLANS[plan_key]
    area_name, area = rules.AREAS[e.zip[:3]]
    lines, total, own = [], Decimal(0), Decimal(0)
    for relation, age, charged in members(e):
        band, af = age_factor(age)
        premium = cents(plan["base"] * af * area * group) if charged else Decimal("0.00")
        total += premium
        if relation == "employee":
            own = premium
        math = f"{money(plan['base'])} base x {af} age {band} x {area} {area_name} x {group} group size = {money(premium)}"
        lines.append({"relation": relation, "age": age, "premium": str(premium),
                      "math": math if charged else f"not charged: only the {rules.CHARGED_CHILDREN} oldest children under 21 are rated"})
    return {"employee": e.id, "total": total, "employee_only": own, "members": lines}


def quote(text: str, contribution: int = 70, plan_key: str = "silver") -> dict:
    people, issues = census.parse(text)
    enrolled = [p for p in people if p.status == "enrolled"]
    waived = len(people) - len(enrolled)
    holds = [f"Row {i['row']} ({i['who']}): {i['problem']}" for i in issues]
    group = size_factor(len(enrolled))
    if group is None:
        holds.append(f"{len(enrolled)} enrolled employees: small-group rates cover 2 to 50, send to an underwriter")
    participation = Decimal(len(enrolled)) / Decimal(len(people)) if people else Decimal(0)
    if people and participation < rules.MIN_PARTICIPATION:
        holds.append(f"Participation {participation:.0%} is below the {rules.MIN_PARTICIPATION:.0%} minimum")

    plans, detail = [], []
    if group is not None:
        share = Decimal(contribution) / 100
        for key, plan in rules.PLANS.items():
            priced = [price_employee(e, key, group) for e in enrolled]
            total = sum((p["total"] for p in priced), Decimal(0))
            employer = sum((cents(p["employee_only"] * share) for p in priced), Decimal(0))
            plans.append({"key": key, "name": plan["name"], "monthly": money(total), "employer": money(employer),
                          "employees": money(total - employer), "avg_employee": money(cents((total - employer) / len(priced))),
                          "deductible": money(plan["deductible"]), "oop_max": money(plan["oop_max"])})
            if key == plan_key:
                detail = [{"employee": p["employee"], "total": money(p["total"]), "employer_pays": money(cents(p["employee_only"] * share)),
                           "members": p["members"]} for p in priced]

    fingerprint = json.dumps([rules.VERSION, contribution, [vars(p) for p in people], issues], sort_keys=True)
    return {"quote_id": "Q-" + hashlib.sha256(fingerprint.encode()).hexdigest()[:10].upper(), "rules_version": rules.VERSION,
            "status": "held" if holds else "ready", "holds": holds, "enrolled": len(enrolled), "waived": waived,
            "contribution": contribution, "selected": plan_key, "plans": plans, "detail": detail}


def release(text: str, contribution: int, plan_key: str, approver: str) -> dict:
    """Recomputes from the census, so a released quote never trusts figures sent by the browser."""
    q = quote(text, contribution, plan_key)
    if q["status"] != "ready":
        return {"released": False, "blockers": q["holds"]}
    if not approver.strip():
        return {"released": False, "blockers": ["A named person has to approve the quote"]}
    chosen = next(p for p in q["plans"] if p["key"] == plan_key)
    return {"released": True, "record": {"quote_id": q["quote_id"], "rules_version": q["rules_version"], "plan": chosen["name"],
                                         "monthly_premium": chosen["monthly"], "employer_share": chosen["employer"],
                                         "approved_by": approver.strip()[:60], "delivery": "simulated, nothing is sent"}}


def estimate(plan_key: str, service: str, paid_so_far: int) -> dict:
    """What a member owes for one in-network service."""
    plan = rules.PLANS[plan_key]
    label, allowed = rules.SERVICES[service]
    paid = min(Decimal(paid_so_far), plan["oop_max"])
    room = plan["oop_max"] - paid
    steps = [f"{label}: the plan's negotiated price is {money(allowed)}"]
    if service in plan["copays"]:
        owed = plan["copays"][service]
        steps.append(f"{plan['name']} charges a flat {money(owed)} copay, deductible does not apply")
    else:
        left = max(plan["deductible"] - paid, Decimal(0))
        to_deductible = min(left, allowed)
        after = cents((allowed - to_deductible) * plan["coinsurance"])
        owed = to_deductible + after
        steps.append(f"{money(left)} of the {money(plan['deductible'])} deductible is left, so you pay {money(to_deductible)} toward it")
        steps.append(f"On the remaining {money(allowed - to_deductible)} you pay {plan['coinsurance']:.0%}: {money(after)}")
    if owed > room:
        owed = room
        steps.append(f"Capped: only {money(room)} is left before the {money(plan['oop_max'])} out-of-pocket maximum")
    return {"plan": plan["name"], "service": label, "you_pay": money(owed), "plan_pays": money(allowed - owed), "steps": steps}
