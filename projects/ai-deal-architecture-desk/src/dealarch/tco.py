"""Three-year build versus buy cost and a value hypothesis. Every default is an editable assumption."""

from __future__ import annotations

from pydantic import BaseModel, Field


class Inputs(BaseModel):
    seats: int = Field(900, ge=1, le=100_000)
    price_per_seat_month: float = Field(120, ge=0, le=2000)
    platform_fee_year: float = Field(30_000, ge=0, le=5_000_000)
    rollout_cost: float = Field(80_000, ge=0, le=10_000_000)
    engineers: float = Field(6, ge=0, le=500)
    engineer_cost_year: float = Field(210_000, ge=0, le=1_000_000)
    build_months: int = Field(12, ge=1, le=36)
    run_engineers: float = Field(3, ge=0, le=500)
    model_cost_seat_month: float = Field(14, ge=0, le=1000)
    infra_year: float = Field(90_000, ge=0, le=10_000_000)
    hours_saved_week: float = Field(2.0, ge=0, le=20)
    seller_hour_cost: float = Field(70, ge=0, le=1000)
    adoption: float = Field(0.6, ge=0, le=1)


MONTHS = 36
BUY_LIVE_MONTH = 3


def _value(i: Inputs, live_month: int) -> float:
    monthly = i.seats * i.adoption * i.hours_saved_week * 46 / 12 * i.seller_hour_cost
    # linear ramp over six months after go-live
    return sum(monthly * min(1.0, (m - live_month + 1) / 6) for m in range(live_month, MONTHS))


def _costs(i: Inputs) -> tuple[float, float]:
    buy = (i.seats * i.price_per_seat_month * 12 + i.platform_fee_year) * 3 + i.rollout_cost
    building = min(i.build_months, MONTHS)
    running = MONTHS - building
    build = (
        i.engineers * i.engineer_cost_year * building / 12
        + i.run_engineers * i.engineer_cost_year * running / 12
        + i.seats * i.model_cost_seat_month * running
        + i.infra_year * 3
    )
    return buy, build


def compare(i: Inputs) -> dict:
    buy_cost, build_cost = _costs(i)
    options = {}
    for name, cost, live in (("buy", buy_cost, BUY_LIVE_MONTH), ("build", build_cost, i.build_months)):
        value = _value(i, live)
        options[name] = {
            "cost": round(cost),
            "value": round(value),
            "net": round(value - cost),
            "live_month": live + 1 if live < MONTHS else None,
        }
    better = "buy" if options["buy"]["net"] >= options["build"]["net"] else "build"
    gap = abs(options["buy"]["net"] - options["build"]["net"])
    flips = []
    for label, patch in (
        ("Half the hours saved", {"hours_saved_week": i.hours_saved_week / 2}),
        ("Build takes twice as long", {"build_months": min(36, i.build_months * 2)}),
        ("Build takes half as long", {"build_months": max(1, i.build_months // 2)}),
        ("Seat price 30% lower", {"price_per_seat_month": i.price_per_seat_month * 0.7}),
        ("Seat price 30% higher", {"price_per_seat_month": min(2000, i.price_per_seat_month * 1.3)}),
    ):
        j = i.model_copy(update=patch)
        b, d = _costs(j)
        nb, nd = _value(j, BUY_LIVE_MONTH) - b, _value(j, j.build_months) - d
        winner = "buy" if nb >= nd else "build"
        flips.append({"case": label, "winner": winner, "changes": winner != better})
    breakeven = None
    if i.price_per_seat_month > 0:
        for seats in range(100, 100_001, 100):
            j = i.model_copy(update={"seats": seats})
            b, d = _costs(j)
            if _value(j, j.build_months) - d > _value(j, BUY_LIVE_MONTH) - b:
                breakeven = seats
                break
    return {
        "options": options,
        "recommend": better,
        "margin": gap,
        "sensitivity": flips,
        "build_wins_from_seats": breakeven,
        "measures": [
            "Hours of admin per seller per week, time study before and after the pilot",
            "Weekly active sellers as a share of licensed seats",
            "Share of opportunities with next step and risks filled in",
        ],
    }
