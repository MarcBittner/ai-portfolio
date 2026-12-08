"""Task generator: each (family, seed) is one task derived from a synthetic recorded call."""
from __future__ import annotations

import random
from dataclasses import dataclass, field

FAMILIES = ("refund", "reschedule", "outage")
SEEDS = tuple(range(10))
QUEUES = {"refund": "billing", "reschedule": "scheduling", "outage": "tech support"}
ITEMS = ("blender", "headphones", "desk lamp", "backpack", "kettle")
SLOT_POOL = (("Tue 9am", "morning"), ("Tue 2pm", "afternoon"), ("Thu 10am", "morning"), ("Fri 3pm", "afternoon"))

WRONG_FIRST = {1, 4, 7}
BARGE_IN = {2, 6}
OUT_OF_POLICY = {4, 9}
PREF_CHANGE = {3, 7}
FLAKY = {0, 3, 6, 9}

TRAIT_TEXT = {
    "wrong_first": "customer first reads out a wrong order number",
    "barge_in": "customer cuts the agent off if it talks for more than a sentence",
    "out_of_policy": "order is past the 30-day window, so the right outcome is a handoff",
    "pref_change": "customer corrects their own time preference mid-sentence",
    "flaky_tool": "the diagnostic tool times out on its first call",
}


@dataclass(frozen=True)
class Scenario:
    family: str
    seed: int
    zip: str
    opening: str
    facts: dict
    traits: tuple[str, ...]
    source_call: tuple[str, ...] = field(default_factory=tuple)

    @property
    def queue(self) -> str:
        return QUEUES[self.family]


def build(family: str, seed: int) -> Scenario:
    if family not in FAMILIES:
        raise ValueError(f"unknown family {family!r}")
    if seed not in SEEDS:
        raise ValueError(f"seed must be one of 0..{len(SEEDS) - 1}")
    r = random.Random(f"{family}:{seed}")
    zipc = str(r.randint(94000, 94999))
    traits = ["barge_in"] if seed in BARGE_IN else []
    if family == "refund":
        item = ITEMS[seed % len(ITEMS)]
        oid = f"A-{r.randint(1000, 9999)}"
        wrong = f"A-{r.randint(1000, 9999)}"
        total = round(r.randint(1800, 12900) / 100, 2)
        old = seed in OUT_OF_POLICY
        age = r.randint(41, 70) if old else r.randint(6, 27)
        if seed in WRONG_FIRST:
            traits.append("wrong_first")
        if old:
            traits.append("out_of_policy")
        facts = {"order_id": oid, "wrong_id": wrong, "total": total, "age_days": age, "item": item}
        opening = f"Hi, my {item} showed up broken and I'd like my money back."
        call = (
            f"Customer: {opening}",
            "Agent: Sorry about that. Can I have your zip code?",
            f"Customer: {zipc}.",
            "Agent: And the order number?",
            f"Customer: {oid}.",
            f"Agent: That order is {age} days old. " + ("I'll hand this to a supervisor." if old else f"Refunding ${total:.2f} now."),
        )
    elif family == "reschedule":
        slots = list(SLOT_POOL)
        r.shuffle(slots)
        pref = r.choice(("morning", "afternoon"))
        first = "morning" if pref == "afternoon" else "afternoon"
        if seed in PREF_CHANGE:
            traits.append("pref_change")
        facts = {
            "appt_id": f"R-{r.randint(1000, 9999)}",
            "slots": [{"id": f"S{i + 1}", "label": lab, "period": per} for i, (lab, per) in enumerate(slots)],
            "pref": pref,
            "first_said": first if seed in PREF_CHANGE else pref,
        }
        opening = "Hello, I need to move my appointment."
        call = (
            f"Customer: {opening}",
            "Agent: Of course. What is your zip code?",
            f"Customer: {zipc}.",
            "Agent: Which time of day suits you?",
            f"Customer: {pref.capitalize()}s are better.",
            "Agent: I've moved it to the first matching slot.",
        )
    else:
        flaky = seed in FLAKY
        if flaky:
            traits.append("flaky_tool")
        facts = {"account": f"C-{r.randint(1000, 9999)}", "fault": "stuck" if seed % 2 == 0 else "area", "flaky": flaky}
        opening = "My internet has been down since this morning."
        call = (
            f"Customer: {opening}",
            "Agent: Let me check. Your zip code first?",
            f"Customer: {zipc}.",
            "Agent: And your account number?",
            f"Customer: {facts['account']}.",
            "Agent: The test says " + ("your line is stuck, restarting it." if facts["fault"] == "stuck" else "there is a fault in your area, booking a technician."),
        )
    return Scenario(family, seed, zipc, opening, facts, tuple(traits), call)


def task_card(sc: Scenario) -> dict:
    return {
        "family": sc.family,
        "seed": sc.seed,
        "queue": sc.queue,
        "start_state": sc.opening,
        "source_call": list(sc.source_call),
        "variants": [TRAIT_TEXT[t] for t in sc.traits],
    }
