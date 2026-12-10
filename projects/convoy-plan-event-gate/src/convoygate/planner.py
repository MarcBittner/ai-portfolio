"""Two planners: a deterministic one, and a model whose output goes through the same gate."""
from __future__ import annotations

import json

from . import llm
from .gate import evaluate_proposal
from .world import UNIT_KG, World

# A plausible-looking draft with the mistakes a model tends to make: heavy trucks on the weak bridge, no escort, a truck in the shop.
FLAWED_SAMPLE = {
    "convoys": [
        {"destination": "AMBER", "route": "R-RIDGE", "trucks": ["T-1"], "load": {"water": 6, "medical": 4}, "depart_hour": 2, "escort": False},
        {"destination": "BIRCH", "route": "R-VALLEY", "trucks": ["T-4", "T-2"], "load": {"fuel": 8, "rations": 4}, "depart_hour": 4, "escort": False},
        {"destination": "CEDAR", "route": "R-PLAIN", "trucks": ["T-3"], "load": {"rations": 5, "parts": 3}, "depart_hour": 6, "escort": False},
    ],
    "rationale": "Take the ridge road to reach the aid station fastest, then fill the other two sites with heavy trucks.",
}


def rules_plan(world: World) -> dict:
    """Greedy: most urgent position first, safest route that arrives in time, fewest trucks that fit."""
    free = [t for t in world.trucks.values() if t.status == "ready"]
    stock = dict(world.depot)
    convoys, skipped = [], []
    for pos in sorted(world.positions.values(), key=lambda p: (p.priority, p.needed_by_hour)):
        routes = sorted((r for r in world.routes.values() if r.to == pos.id and r.open and r.hours <= pos.needed_by_hour),
                        key=lambda r: (r.risk != "low", r.hours))
        if any(stock.get(k, 0) < q for k, q in pos.needs.items()):
            skipped.append(f"{pos.name}: depot stock is short")
            continue
        weight = sum(UNIT_KG[k] * q for k, q in pos.needs.items())
        for route in routes:
            picked, capacity = [], 0
            for t in sorted(free, key=lambda t: -t.payload_kg):
                if capacity >= weight:
                    break
                if t.empty_kg + t.payload_kg <= route.bridge_limit_kg:
                    picked.append(t)
                    capacity += t.payload_kg
            if capacity >= weight:
                break
        else:
            skipped.append(f"{pos.name}: no open route with enough trucks arrives in time")
            continue
        # Drop to a smaller truck where the last one is mostly empty.
        spare = capacity - weight
        last = picked[-1]
        smaller = next((t for t in free if t not in picked and t.payload_kg < last.payload_kg and last.payload_kg - t.payload_kg <= spare), None)
        if smaller:
            picked[-1] = smaller
        for t in picked:
            free.remove(t)
        for k, q in pos.needs.items():
            stock[k] -= q
        slack = pos.needed_by_hour - route.hours
        convoys.append({"destination": pos.id, "route": route.id, "trucks": [t.id for t in picked], "load": dict(pos.needs),
                        "depart_hour": min(slack, 2), "escort": route.risk == "high"})
    note = "Most urgent first, lowest-risk route that still arrives in time."
    if skipped:
        note += " Not planned: " + "; ".join(skipped) + "."
    return {"convoys": convoys, "rationale": note[:600]}


SYSTEM = (
    "You plan resupply convoys. Reply with ONE JSON object and nothing else: "
    '{"convoys":[{"destination":"ID","route":"ID","trucks":["ID"],"load":{"water":1},"depart_hour":0,"escort":false}],"rationale":"one sentence"}. '
    "Rules: use each ready truck at most once; load weight must fit the trucks; empty weight plus load of each truck must not exceed the route bridge limit; "
    "depart_hour plus route hours must not exceed needed_by_hour; high risk routes need escort true; never use closed routes."
)


def brief(world: World) -> str:
    lines = [f"depot {json.dumps(world.depot)}", f"kg per unit {json.dumps(UNIT_KG)}"]
    lines += [f"position {p.id} priority {p.priority} needs {json.dumps(p.needs)} needed_by_hour {p.needed_by_hour}" for p in world.positions.values()]
    lines += [f"route {r.id} to {r.to} hours {r.hours} bridge_limit_kg {r.bridge_limit_kg} risk {r.risk} {'open' if r.open else 'CLOSED'}" for r in world.routes.values()]
    lines += [f"truck {t.id} payload_kg {t.payload_kg} empty_kg {t.empty_kg} {t.status}" for t in world.trucks.values()]
    return "\n".join(lines)


def parse_json(text: str) -> object:
    """The first JSON object in the reply; anything else is handed to the schema stage to reject."""
    start = text.find("{")
    if start < 0:
        return text[:200]
    try:
        return json.JSONDecoder().raw_decode(text[start:])[0]
    except ValueError:
        return text[:200]


def model_plan(world: World, visitor: str = "") -> tuple[list[dict], str]:
    """Draft, gate, and give the model one repair round with the gate's reasons."""
    attempts: list[dict] = []
    prompt = brief(world)
    for _ in range(2):
        reply = llm.chat(SYSTEM, prompt, visitor, max_tokens=450, retries=1)
        if reply is None:
            break
        raw = parse_json(reply.text)
        result = evaluate_proposal(raw, world)
        attempts.append({"proposal": raw, "gate": result, "source": llm.source_label(reply)})
        if result["passed"]:
            return attempts, attempts[-1]["source"]
        reasons = "\n".join(v["message"] for v in result["violations"][:6])
        prompt = f"{brief(world)}\n\nYour last plan was rejected:\n{reasons}\nReturn a corrected plan."
    return attempts, attempts[-1]["source"] if attempts else llm.source_label(None)
