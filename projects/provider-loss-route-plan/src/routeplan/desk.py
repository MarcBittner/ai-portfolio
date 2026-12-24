"""Everything the page shows, worked out from what the browser sends. The server keeps nothing about a visitor."""
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from . import catalog as cat
from .contract import Recording, check
from .plan import solve
from .simulate import World, revenue, run

LOW_MARGIN = 20


class BadCatalog(ValueError):
    pass


class State(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    catalog: str | None = Field(None, max_length=400_000)
    recordings: dict[str, Recording] = Field({}, max_length=12)
    survive: float = Field(100, ge=0, le=100)
    spare: float = Field(5, ge=0, le=50)


def load(state: State) -> tuple[cat.Catalog, dict[str, Recording]]:
    if state.catalog is None:
        catalog, seen = cat.sample(), cat.recordings()["recorded"]
    else:
        seen = {}
        try:
            catalog = cat.Catalog.model_validate_json(state.catalog)
        except ValidationError as error:
            first = error.errors()[0]
            where = " › ".join(str(x + 1) if isinstance(x, int) else str(x) for x in first["loc"])
            raise BadCatalog(f"{where + ': ' if where else ''}{first['msg'].removeprefix('Value error, ')}.") from error
    ids = {p.id for p in catalog.providers}
    merged = {p: r if isinstance(r, Recording) else Recording(**r) for p, r in {**seen, **state.recordings}.items() if p in ids}
    return catalog, merged


def world_of(state: State) -> tuple[World, dict[str, Recording]]:
    catalog, recordings = load(state)
    return World(catalog, {p: check(r) for p, r in recordings.items()}), recordings


def lost(result: dict) -> float:
    return result["unserved"] + result["broken"]


def table_view(world: World, table: dict | None) -> dict:
    normal = run(world, table)
    losses = {p.id: run(world, table, p.id) for p in world.catalog.providers}
    worst = max(losses, key=lambda p: lost(losses[p]))
    for r in [normal, *losses.values()]:
        for k in ("unserved", "broken", "cost_day", "revenue_day"):
            r[k] = round(r[k], 1)
        for x in r["routes"].values():
            for k in ("unserved", "broken", "cost_day", "revenue_day"):
                x[k] = round(x[k], 1)
    return {"normal": normal, "losses": losses, "worst": worst, "worst_lost": round(lost(losses[worst]), 1)}


def dedicated_view(world: World, table: dict) -> list[dict]:
    """A dedicated endpoint against the same tokens bought by the token."""
    out, catalog = [], world.catalog
    for d in catalog.dedicated:
        used = table["normal"]["load"][d.id]
        other = 0.0
        for r in catalog.routes:
            share = table["normal"]["routes"][r.id]["shares"].get(d.id, 0) / 100
            prices = [world.cost(r, p.id) for p in catalog.providers if not world.why_not(r, p.id)]
            if share and prices:
                other += share * r.day_mtok * min(prices)
        out.append({"id": d.id, "used": round(100 * used / d.capacity_ktpm), "cost_day": d.cost_day, "by_token": round(other)})
    return out


def desk(state: State) -> dict:
    world, recordings = world_of(state)
    catalog = world.catalog
    table = solve(world, state.survive, state.spare)
    today, plan = table_view(world, None), table_view(world, table)
    cheapest = run(world, solve(world, 0, state.spare, stay=0))
    routes = []
    for r in catalog.routes:
        earn = revenue(r)
        routes.append({
            "id": r.id, "need": r.need, "private": r.private, "peak_ktpm": r.peak_ktpm,
            "earns": round(earn, 3), "today": {"weights": r.weights, "fallbacks": r.fallbacks}, "plan": table[r.id],
            "cells": {t: {"why_not": world.why_not(r, t),
                          "cost": round(world.cost(r, t), 3) if catalog.serves(t, r.model) else None} for t in catalog.targets()},
        })
    return {
        "sample": state.catalog is None, "routes": routes, "today": today, "plan": plan,
        "cheapest_day": round(cheapest["cost_day"], 1), "peak_ktpm": sum(r.peak_ktpm for r in catalog.routes),
        "targets": [{"id": t, "home": catalog.home(t), "limit": catalog.limit(t), "dedicated": catalog.home(t) != t}
                    for t in catalog.targets()],
        "providers": [{"id": p.id, "keeps_prompts": p.keeps_prompts, "contract": world.contracts.get(p.id),
                       "recording": recordings.get(p.id)} for p in catalog.providers],
        "after_fix": cat.recordings()["after_fix"] if state.catalog is None else {},
        "dedicated": dedicated_view(world, plan), "low_margin": LOW_MARGIN,
    }


def order(state: State) -> list[dict]:
    """One route at a time, so that no step on the way is worse than it has to be."""
    world, _ = world_of(state)
    table = solve(world, state.survive, state.spare)
    losses = [p.id for p in world.catalog.providers]
    left = [r.id for r in world.catalog.routes
            if {t: w for t, w in r.weights.items() if w} != table[r.id]["weights"] or table[r.id]["if_down"]]
    peak = {r.id: r.peak_ktpm for r in world.catalog.routes}
    left.sort(key=lambda r: -peak[r])
    done, steps = {}, []

    def judge(rid):
        trial = {**done, rid: table[rid]}
        now = run(world, trial)
        return round(lost(now), 3), max(round(lost(run(world, trial, s)), 3) for s in losses)

    while left:
        # With a long table only the largest open routes are compared, so the answer stays quick.
        scored = [(judge(r), i, r) for i, r in enumerate(left[: max(1, 80 // len(world.catalog.routes))])]
        (now, worst), _, best = min(scored)
        done[best] = table[best]
        left.remove(best)
        steps.append({"route": best, "now": round(now, 1), "worst": round(worst, 1)})
    return steps


def config(state: State) -> dict:
    """The plan as a file: normal weights, and where a lost provider's share goes."""
    world, _ = world_of(state)
    return {"routes": solve(world, state.survive, state.spare)}
