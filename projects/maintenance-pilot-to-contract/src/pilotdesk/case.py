"""Pilot exit criteria and what a production contract is worth to each side."""
from pydantic import BaseModel, Field

from . import pilot


class Terms(BaseModel):
    threshold: float = Field(0.5, ge=0.05, le=0.95)
    fleet: int = Field(600, ge=10, le=100_000)
    failures_per_motor_year: float = Field(0.08, ge=0.001, le=2)
    failure_cost: float = Field(18_000, ge=0, le=1_000_000)
    planned_cost: float = Field(3_500, ge=0, le=1_000_000)
    inspection_cost: float = Field(450, ge=0, le=100_000)
    price_per_motor_year: float = Field(240, ge=0, le=100_000)
    cost_per_motor_year: float = Field(70, ge=0, le=100_000)
    onboarding_fee: float = Field(40_000, ge=0, le=10_000_000)
    min_caught_pct: float = Field(80, ge=0, le=100)
    min_lead_weeks: float = Field(3, ge=0, le=16)
    max_false_alarms: int = Field(2, ge=0, le=24)
    min_usable_pct: float = Field(90, ge=0, le=100)


def money(value: float) -> str:
    return f"{'-' if value < 0 else ''}${abs(value):,.0f}"


def assess(terms: Terms) -> dict:
    r = pilot.results(terms.threshold)
    d = r["detector"]
    caught_pct = round(100 * len(d["caught"]) / d["defects"])
    healthy = pilot.PILOT_MOTORS - d["defects"]
    criteria = [
        {"name": "Bearing defects caught before the motor was pulled", "target": f"at least {terms.min_caught_pct:g}%",
         "actual": f"{caught_pct}% ({len(d['caught'])} of {d['defects']})", "met": caught_pct >= terms.min_caught_pct},
        {"name": "Median warning before the motor was pulled", "target": f"at least {terms.min_lead_weeks:g} weeks",
         "actual": f"{d['lead_weeks']:g} weeks", "met": d["lead_weeks"] >= terms.min_lead_weeks},
        {"name": "Healthy motors flagged", "target": f"at most {terms.max_false_alarms}",
         "actual": str(len(d["false_alarms"])), "met": len(d["false_alarms"]) <= terms.max_false_alarms},
        {"name": "Readings usable after data checks", "target": f"at least {terms.min_usable_pct:g}%",
         "actual": f"{r['usable_pct']:g}%", "met": r["usable_pct"] >= terms.min_usable_pct},
    ]
    failures = terms.fleet * terms.failures_per_motor_year
    avoided = failures * len(d["caught"]) / d["defects"] * max(0.0, terms.failure_cost - terms.planned_cost)
    # Pilot false alarms per healthy motor, scaled from the pilot length to a year.
    wasted = len(d["false_alarms"]) / healthy * (52 / pilot.WEEKS) * terms.fleet * terms.inspection_cost
    fee = terms.fleet * terms.price_per_motor_year
    value = avoided - wasted
    net = value - fee
    ratio = value / fee if fee else 0.0
    margin = (fee - terms.fleet * terms.cost_per_motor_year) / fee if fee else 0.0
    failed = [c["name"] for c in criteria if not c["met"]]
    if failed:
        verdict, why = "Extend the pilot", "Exit criteria not met: " + "; ".join(failed).lower() + "."
    elif ratio < 2 or margin < 0.5:
        verdict, why = "Reprice before proposing", (
            "The detector passes, but the customer gets less than twice the fee back "
            "or the gross margin is under half.")
    else:
        verdict, why = "Propose the production contract", "All four exit criteria are met and the price holds."
    return {"criteria": criteria, "verdict": verdict, "why": why,
            "money": {"avoided": round(avoided), "wasted": round(wasted), "fee": round(fee), "net": round(net),
                      "ratio": round(ratio, 1), "margin_pct": round(margin * 100),
                      "first_year_revenue": round(fee + terms.onboarding_fee),
                      "payback_months": round(terms.onboarding_fee / (net / 12), 1) if net > 0 else None},
            "results": r}
