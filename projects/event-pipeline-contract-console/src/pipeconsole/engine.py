"""Code decides status, paging and the fix. The model only explains, and its answer is checked."""

from __future__ import annotations

import json
import math
import re

from . import domain, llm

COST_SPIKE = 1.4
TYPES = {"string": (str,), "integer": (int,), "number": (int, float), "boolean": (bool,)}
BY_ID = {p["id"]: p for p in domain.PIPELINES}


def check_contract(contract: dict, readers: dict, events: list) -> dict:
    breaks: dict[tuple[str, str], int] = {}
    added: set[str] = set()
    bad = 0
    for event in events:
        if not isinstance(event, dict):
            breaks[("(event)", "is not an object")] = breaks.get(("(event)", "is not an object"), 0) + 1
            bad += 1
            continue
        found = []
        for name, rule in contract.items():
            if name not in event or event[name] is None:
                if rule.get("required"):
                    found.append((name, "required field is missing"))
                continue
            value = event[name]
            ok = isinstance(value, TYPES[rule["type"]])
            if isinstance(value, bool) and rule["type"] != "boolean":
                ok = False
            if not ok:
                found.append((name, f"should be {rule['type']}"))
            elif "values" in rule and value not in rule["values"]:
                found.append((name, "value is not in the agreed list"))
        added.update(k for k in event if k not in contract)
        for key in found:
            breaks[key] = breaks.get(key, 0) + 1
        bad += bool(found)
    return {
        "checked": len(events),
        "broken": bad,
        "breaks": [{"field": f, "problem": p, "events": n, "readers": readers.get(f, [])}
                   for (f, p), n in breaks.items()],
        "new_fields": sorted(added),
    }


def lag(p: dict) -> dict:
    active = min(p["consumers"], p["partitions"])
    capacity = active * p["per_consumer_per_s"]
    seconds = round(p["lag_events"] / p["events_per_s"])
    needed = math.ceil(p["events_per_s"] * 1.25 / p["per_consumer_per_s"])
    after = max(needed, p["consumers"]) * p["per_consumer_per_s"]
    spare = after - p["events_per_s"]
    return {
        "events_waiting": p["lag_events"], "seconds_behind": seconds, "slo_seconds": p["slo_lag_s"],
        "capacity_per_s": capacity, "arriving_per_s": p["events_per_s"],
        "falling_behind": capacity < p["events_per_s"],
        "consumers": p["consumers"], "partitions": p["partitions"], "consumers_needed": needed,
        "drain_minutes_after_fix": math.ceil(p["lag_events"] / spare / 60) if spare > 0 else None,
    }


def cost(p: dict) -> dict:
    ratio = p["cost_day"] / p["cost_baseline"]
    return {
        "per_day_usd": p["cost_day"], "usual_usd": p["cost_baseline"], "times_usual": round(ratio, 2),
        "usd_per_million_events": round(p["cost_day"] / (p["events_per_s"] * 86400 / 1e6), 2),
        "small_files": p["small_files"], "spike": ratio >= COST_SPIKE,
    }


def assess(p: dict, events: list | None = None) -> dict:
    contract = check_contract(p["contract"], p["readers"], p["sample"] if events is None else events)
    behind, money = lag(p), cost(p)
    status, page, fixes = "healthy", "none", []
    if behind["seconds_behind"] > p["slo_lag_s"]:
        status, page = "lagging", "ticket"
        fixes.append("scale_consumers" if behind["consumers_needed"] <= p["partitions"]
                     else "add_partitions")
    if money["spike"]:
        status = "cost_spike" if status == "healthy" else status
        page = "ticket"
        if p["small_files"] > 10_000:
            fixes.append("compact_files")
    if contract["broken"]:
        status, page = "contract_broken", "page" if p["money"] else "ticket"
        fixes.insert(0, "quarantine_events")
    return {
        "id": p["id"], "title": p["title"], "kind": p["kind"], "route": p["route"],
        "story": p["story"], "status": status, "page": page, "fixes": fixes or ["no_action"],
        "lag": behind, "cost": money, "contract": contract,
    }


def facts(a: dict) -> str:
    return json.dumps({k: a[k] for k in ("title", "status", "page", "lag", "cost", "contract")})


def template_note(a: dict) -> str:
    c, behind, money = a["contract"], a["lag"], a["cost"]
    if a["status"] == "contract_broken":
        first = c["breaks"][0]
        readers = ", ".join(first["readers"]) or "no known reader"
        return (f"{c['broken']} of {c['checked']} events break the contract: field "
                f"{first['field']} {first['problem']}. It is read by: {readers}.")
    if a["status"] == "lagging":
        return (f"{behind['seconds_behind']} seconds behind against a target of "
                f"{behind['slo_seconds']}. {behind['arriving_per_s']} events a second arrive and "
                f"the consumers handle {behind['capacity_per_s']}.")
    if a["status"] == "cost_spike":
        return (f"Costs ${money['per_day_usd']} a day against a usual ${money['usual_usd']}, "
                f"with {money['small_files']} small files in the table.")
    extra = f" New fields {', '.join(c['new_fields'])} do not break anything." if c["new_fields"] else ""
    return "On time, within budget and inside its contract." + extra


def _numbers(text: str) -> set[float]:
    return {float(n) for n in re.findall(r"\d+(?:\.\d+)?", text.replace(",", ""))}


def validate(reply: str, a: dict) -> tuple[dict | None, str]:
    match = re.search(r"\{.*\}", reply, re.S)
    try:
        data = json.loads(match.group(0)) if match else None
    except json.JSONDecodeError:
        data = None
    if not isinstance(data, dict):
        return None, "the reply was not JSON"
    note, action = data.get("note"), data.get("action")
    if not isinstance(note, str) or not note.strip():
        return None, "the reply had no note"
    if action not in a["fixes"]:
        return None, f"it chose '{action}', which the checks do not allow here"
    invented = _numbers(note) - _numbers(facts(a))
    if invented:
        return None, f"it stated a number that is not in the facts ({sorted(invented)[0]:g})"
    return {"note": note.strip(), "action": action}, ""


def explain(a: dict, visitor: str = "") -> dict:
    system = ("You write short on-call notes for a data platform. Reply with one JSON object and "
              "nothing else. Use only numbers that appear in the facts.")
    shape = json.dumps({"note": "<two short sentences for the owning team>", "action": a["fixes"][0]})
    prompt = f"Facts: {facts(a)}\n\nReply in exactly this shape, keeping the action text as written:\n{shape}"
    try:
        reply = llm.chat(system, prompt, visitor=visitor, max_tokens=160)
    except llm.GatewayUnavailable:
        return {"note": template_note(a), "action": a["fixes"][0],
                "source": "Written by code: the model did not answer."}
    good, why = validate(reply["text"], a)
    if good is None:
        return {"note": template_note(a), "action": a["fixes"][0],
                "source": f"Written by code: the model's draft was rejected because {why}."}
    who = reply["label"] or reply["model"] or reply["tier"]
    return {**good, "source": f"Written by {who} ({reply['tier']} tier) and checked by code."}


def evaluate() -> dict:
    rows = []
    for pid, (status, page, fix) in domain.LABELS.items():
        a = assess(BY_ID[pid])
        rows.append({"pipeline": a["title"], "expected": f"{status} / {page} / {fix}",
                     "got": f"{a['status']} / {a['page']} / {a['fixes'][0]}",
                     "pass": (a["status"], a["page"], a["fixes"][0]) == (status, page, fix)})
    return {"passed": sum(r["pass"] for r in rows), "total": len(rows), "rows": rows}
