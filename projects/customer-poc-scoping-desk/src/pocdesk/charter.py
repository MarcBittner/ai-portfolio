"""PoC charter: scope, interfaces, success criteria and work packages for the Solutions Engineers.

Scope is sized to the capacity the timeline allows, and the charter says what was cut to fit.
"""

from __future__ import annotations

KERNEL_DAYS = 3
FIXED_DAYS = 11
SE_COUNT = 2
UTILISATION = 0.8
DEFAULT_KERNELS = 6


def capacity_days(weeks: int) -> int:
    return int(weeks * 5 * SE_COUNT * UTILISATION)


def sized_kernels(weeks: int, spike_days: int) -> int:
    free = capacity_days(weeks) - FIXED_DAYS - spike_days
    return max(0, min(DEFAULT_KERNELS, free // KERNEL_DAYS))


def charter(disc: dict, ts: dict, pick: str | None = None) -> dict:
    facts, constraints = disc["facts"], disc["constraints"]
    chosen = pick or ts["winner"]
    if chosen is None:
        return {"error": "every candidate was eliminated by a hard constraint; re-open discovery before scoping a proof of concept"}
    if chosen not in ts["ranking"]:
        return {"error": f"option {chosen} was eliminated by a hard constraint"}
    name = next(c["name"] for c in ts["candidates"] if c["id"] == chosen)
    weeks = facts.get("timeline", {}).get("value")
    spike_days = sum(s["days"] for s in ts["spikes"] if s["candidate"] == chosen)
    kernels = sized_kernels(weeks, spike_days) if weeks else DEFAULT_KERNELS
    lang = facts.get("source", {}).get("value", "source language not yet stated")
    target = facts.get("target", {}).get("value", "target hardware not yet stated")
    proposed = "proposed, confirm with the customer"
    crit = []
    if "success" in facts:
        crit.append({"measure": f"{facts['success']['value']} on {target}", "origin": "customer said", "quote": facts["success"]["quote"]})
    for c in constraints:
        if c["kind"] == "hard real-time":
            crit.append({"measure": f"each frame inside {c['value']} on {target}", "origin": "customer said", "quote": c["quote"]})
        if c["kind"] == "numerical fidelity":
            crit.append({"measure": "output matches the reference bit-exact or inside the documented tolerance on every golden vector",
                         "origin": "customer said", "quote": c["quote"]})
    if "verification" in facts:
        crit.append({"measure": f"independent verification report for all {kernels} kernels that the customer's reviewer can read",
                     "origin": "customer said", "quote": facts["verification"]["quote"]})
    crit.append({"measure": f"{kernels} representative kernels end to end, chosen with the customer in week 1", "origin": proposed, "quote": ""})
    wps = [
        {"id": "WP1", "title": "Close discovery gaps and freeze scope", "owner": "Solutions Architect", "days": 3},
        {"id": "WP2", "title": "Select kernels and capture golden reference outputs", "owner": "Solutions Engineer", "days": 2 + kernels},
        {"id": "WP3", "title": "Run the targeted spikes", "owner": "Solutions Engineer", "days": spike_days},
        {"id": "WP4", "title": f"Build the {kernels} kernels with option {chosen}", "owner": "Solutions Engineer", "days": 3 * kernels // 2 + 3},
        {"id": "WP5", "title": "Assemble the verification evidence", "owner": "Solutions Engineer + core engineering", "days": 3 + kernels // 2},
        {"id": "WP6", "title": "Demonstration and go / no-go review", "owner": "Solutions Architect", "days": 3},
    ]
    used = sum(w["days"] for w in wps)
    cap = capacity_days(weeks) if weeks else None
    gates = [{"after": "WP3", "decision": "Any spike exit missed: switch to the runner-up option or stop"},
             {"after": "WP4", "decision": "Fewer than half the kernels meeting the success measures: narrow scope, do not extend time"},
             {"after": "WP6", "decision": "Customer decides on a funded follow-on using the measures above"}]
    note = None
    if weeks and kernels < DEFAULT_KERNELS:
        note = f"{weeks} weeks of {SE_COUNT} Solutions Engineers at {int(UTILISATION * 100)}% is {cap} person-days, so scope is cut from {DEFAULT_KERNELS} to {kernels} kernels."
    if weeks and kernels == 0:
        note = f"{weeks} weeks does not cover the fixed work and the spikes ({FIXED_DAYS + spike_days} days against {cap}); extend the timeline or drop a spike."
    return {"chosen": chosen, "chosen_name": name, "scope": f"Move {kernels} representative {lang} kernels to {target} using: {name}.",
            "out_of_scope": ["Whole-program migration", "Production certification", "Integration with the customer's flight software"],
            "interfaces": {"in": [f"{lang} source for the selected kernels", "Golden input and output vectors from the customer's reference"],
                           "out": [f"Code for {target}", "Equivalence and measurement report", "Open-issues list for the follow-on"]},
            "success_criteria": crit, "work_packages": wps, "days_planned": used, "days_capacity": cap, "kernels": kernels,
            "scope_note": note, "gates": gates}
