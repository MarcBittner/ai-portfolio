from __future__ import annotations

from .data import REQUESTS

LAYERS = ("frontend", "backend", "data")


def get_request(rid: str) -> dict | None:
    return next((r for r in REQUESTS if r["id"] == rid), None)


def scope(req: dict, budget_days: int) -> dict:
    by_name = {p["name"]: p for p in req["pieces"]}
    chosen: dict[str, str] = {}

    def take(name: str, why: str) -> None:
        if name in chosen:
            return
        for dep in by_name[name]["requires"]:
            take(dep, f"required by {name}")
        chosen[name] = why

    for p in req["pieces"]:
        if p["need"]:
            take(p["name"], "serves the request directly")
    used = sum(by_name[n]["days"] for n in chosen)

    rest = sorted((p for p in req["pieces"] if p["name"] not in chosen), key=lambda p: (-p["value"] / p["days"], p["name"]))
    deferred = []
    for p in rest:
        missing = [d for d in p["requires"] if d not in chosen]
        if not missing and used + p["days"] <= budget_days:
            chosen[p["name"]] = "fits the budget with the best value per day"
            used += p["days"]
        else:
            why = f"needs {missing[0]}, which is not in v1" if missing else f"{p['days']} days would pass the {budget_days}-day budget"
            deferred.append({**p, "why": why})

    v1 = [{**by_name[n], "why": w} for n, w in chosen.items()]
    layers = {layer: sum(p["days"] for p in v1 if p["layer"] == layer) for layer in LAYERS}
    return {
        "request": req["id"], "budget_days": budget_days, "v1": v1, "deferred": deferred, "days": used, "layers": layers,
        "over_budget": used > budget_days,
        "note": (f"The pieces the request cannot work without take {used} days, over the {budget_days}-day budget. "
                 "Split the request or raise the budget before design starts.") if used > budget_days else "",
    }
