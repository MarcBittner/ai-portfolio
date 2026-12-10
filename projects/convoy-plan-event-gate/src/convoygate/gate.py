"""The gate. A proposal is data from an untrusted source (a model) until both stages pass."""
from __future__ import annotations

from collections import Counter

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from .world import UNIT_KG, World

Cargo = dict[str, int]


class Convoy(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    destination: str
    route: str
    trucks: list[str] = Field(min_length=1, max_length=9)
    load: Cargo = Field(min_length=1)
    depart_hour: int = Field(ge=0, le=72)
    escort: bool


class Plan(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    convoys: list[Convoy] = Field(min_length=1, max_length=8)
    rationale: str = Field("", max_length=600)


def violation(code: str, message: str, convoy: int | None = None) -> dict:
    return {"code": code, "message": message, "convoy": convoy}


def check_schema(raw: object) -> tuple[Plan | None, list[dict]]:
    try:
        return Plan.model_validate(raw), []
    except ValidationError as e:
        return None, [violation("SCHEMA", f"{'.'.join(str(x) for x in err['loc']) or 'plan'}: {err['msg']}") for err in e.errors()[:6]]


def check_constraints(plan: Plan, world: World) -> list[dict]:
    out: list[dict] = []
    used: Counter[str] = Counter()
    drawn: Counter[str] = Counter()
    delivered: dict[str, Counter[str]] = {p: Counter() for p in world.positions}
    for i, c in enumerate(plan.convoys, 1):
        pos, route = world.positions.get(c.destination), world.routes.get(c.route)
        unknown = [f"destination {c.destination}"] if not pos else []
        unknown += [f"route {c.route}"] if not route else []
        unknown += [f"truck {t}" for t in c.trucks if t not in world.trucks]
        unknown += [f"cargo {k}" for k in c.load if k not in UNIT_KG]
        if unknown:
            out.append(violation("UNKNOWN_REF", f"Convoy {i} names things that do not exist: {', '.join(unknown)}", i))
            continue
        if any(q <= 0 for q in c.load.values()):
            out.append(violation("BAD_QUANTITY", f"Convoy {i} carries a zero or negative quantity", i))
            continue
        used.update(c.trucks)
        drawn.update(c.load)
        trucks = [world.trucks[t] for t in c.trucks]
        for t in trucks:
            if t.status != "ready":
                out.append(violation("TRUCK_UNAVAILABLE", f"Truck {t.id} is not ready (status: {t.status})", i))
        if route.to != pos.id:
            out.append(violation("WRONG_ROUTE", f"{route.name} does not reach {pos.name}", i))
        if not route.open:
            out.append(violation("ROUTE_CLOSED", f"{route.name} is closed", i))
        weight = sum(UNIT_KG[k] * q for k, q in c.load.items())
        capacity = sum(t.payload_kg for t in trucks)
        if weight > capacity:
            out.append(violation("OVER_PAYLOAD", f"Convoy {i} loads {weight:,} kg on trucks rated for {capacity:,} kg", i))
        # Load is taken as spread across trucks in proportion to their rated payload.
        share = min(weight / capacity, 1.0)
        heavy = [t.id for t in trucks if t.empty_kg + t.payload_kg * share > route.bridge_limit_kg]
        if heavy:
            out.append(violation("BRIDGE_LIMIT", f"{', '.join(heavy)} loaded would exceed the {route.bridge_limit_kg:,} kg bridge on {route.name}", i))
        arrive = c.depart_hour + route.hours
        if arrive > pos.needed_by_hour:
            out.append(violation("LATE", f"Arrives at hour {arrive}; {pos.name} runs short at hour {pos.needed_by_hour}", i))
        if route.risk == "high" and not c.escort:
            out.append(violation("NO_ESCORT", f"{route.name} is high risk and the convoy has no escort", i))
        delivered[pos.id].update(c.load)
    for truck, n in used.items():
        if n > 1:
            out.append(violation("TRUCK_REUSED", f"Truck {truck} is assigned to {n} convoys"))
    for cargo, q in drawn.items():
        if q > world.depot.get(cargo, 0):
            out.append(violation("DEPOT_SHORT", f"Plan draws {q} {cargo}; the depot holds {world.depot.get(cargo, 0)}"))
    for p in world.positions.values():
        if p.priority == 1:
            short = {k: q - delivered[p.id][k] for k, q in p.needs.items() if delivered[p.id][k] < q}
            if short:
                out.append(violation("PRIORITY_UNMET", f"{p.name} is priority 1 and still short {', '.join(f'{q} {k}' for k, q in short.items())}"))
    return out


def review_tier(plan: Plan, world: World) -> dict:
    reasons = [f"{world.routes[c.route].name} is high risk" for c in plan.convoys if c.route in world.routes and world.routes[c.route].risk == "high"]
    if any("medical" in c.load for c in plan.convoys):
        reasons.append("medical cargo")
    if reasons:
        return {"tier": "high", "approvers_required": 2, "reasons": sorted(set(reasons))}
    return {"tier": "standard", "approvers_required": 1, "reasons": ["low-risk routes, no medical cargo"]}


def evaluate_proposal(raw: object, world: World) -> dict:
    plan, errors = check_schema(raw)
    if plan is None:
        return {"passed": False, "stage": "schema", "violations": errors, "review": None, "world_version": world.version}
    violations = check_constraints(plan, world)
    return {"passed": not violations, "stage": "constraints", "violations": violations,
            "review": None if violations else review_tier(plan, world), "world_version": world.version}
