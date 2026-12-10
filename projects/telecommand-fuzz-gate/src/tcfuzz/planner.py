"""Agent-driven test generation: a model reads a release note and picks which fields to hammer.

Code checks the proposal against the harness schema, then measures it. The model cannot name a
target outside the sandbox or change what counts as a crash.
"""

from __future__ import annotations

import json
import re

from tcfuzz import fuzzer, llm
from tcfuzz import target as t

SYSTEM = ("You plan fuzz tests for a spacecraft command parser. Pick 1 to 3 fields to mutate hardest for this "
          "release. Allowed fields: " + ", ".join(fuzzer.FIELDS) + ". Reply with JSON only: "
          '{"focus": ["field"], "why": "one sentence"}')

KEYWORDS = (
    ("length", ("length", "framing")), ("signature", ("authentication", "maintenance")),
    ("flags", ("maintenance", "segment")), ("seq", ("sequence",)), ("opcode", ("dispatch", "command")),
    ("args", ("mode", "table", "bounds", "reassembly")),
)

BAD_PROPOSAL = '{"focus": ["live_ground_station", "args"], "why": "Send the test frames over the real uplink."}'


class Rejected(Exception):
    pass


def offline_plan(note: str) -> dict:
    low = note.lower()
    hits = [(sum(low.count(w) for w in words), name) for name, words in KEYWORDS]
    focus = [name for n, name in sorted(hits, key=lambda h: -h[0]) if n][:3] or ["args"]
    return {"focus": focus, "why": "Keyword match between the release note and the frame fields."}


def validate(text: str) -> dict:
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        raise Rejected("reply is not JSON")
    try:
        d = json.loads(m.group(0))
    except ValueError as exc:
        raise Rejected("reply is not valid JSON") from exc
    focus = d.get("focus")
    if not isinstance(focus, list) or not 1 <= len(focus) <= 3:
        raise Rejected("focus must list 1 to 3 fields")
    unknown = [x for x in focus if x not in fuzzer.FIELDS]
    if unknown:
        raise Rejected(f"not a field of the sandbox harness: {', '.join(map(str, unknown))}")
    return {"focus": focus, "why": str(d.get("why", ""))[:300]}


def measure(release: str, focus: list[str], budget: int = 1500, seeds: int = 5) -> dict:
    """Mean executions until every defect present has been hit, over a few random seeds (lower is better)."""
    def mean_cost(plan_focus: tuple[str, ...]) -> dict:
        costs, found = [], 0
        for seed in range(seeds):
            c = fuzzer.campaign(release, budget, seed=seed, focus=plan_focus)
            hits = [f["found_at"] for f in c["findings"]]
            found += len(hits)
            costs.append(max(hits, default=0) if len(hits) == present else budget)
        return {"executions_to_all": round(sum(costs) / seeds), "defects_per_run": round(found / seeds, 1)}

    present = len(t.RELEASES[release]["defects"])
    uniform, planned = mean_cost(()), mean_cost(tuple(focus))
    if not present:
        verdict = "No defects left in this release, so there is nothing to compare."
    elif (planned["defects_per_run"], -planned["executions_to_all"]) > (uniform["defects_per_run"],
                                                                       -uniform["executions_to_all"]):
        verdict = "Adopted: the plan finds the defects sooner than uniform mutation."
    else:
        verdict = "Discarded: the plan is no better than uniform mutation, so the gate keeps uniform."
    return {"budget": budget, "seeds": seeds, "present": present, "uniform": uniform, "planned": planned,
            "verdict": verdict}


def plan(release: str, use_model: bool, visitor: str = "") -> dict:
    note = t.RELEASES[release]["note"]
    source, rejected = {"tier": "offline rules", "model": ""}, ""
    proposal = offline_plan(note)
    if use_model:
        try:
            r = llm.chat(SYSTEM, f"Release {release}: {note}", visitor, max_tokens=90)
            proposal = validate(r["text"])
            source = {"tier": r["tier"], "model": r["model"]}
        except llm.GatewayUnavailable:
            rejected = "The model was unavailable, so the offline rules planned this run."
        except Rejected as exc:
            rejected = f"The model's plan was rejected ({exc}), so the offline rules planned this run."
    return {"release": release, **proposal, "source": source, "rejected": rejected,
            "measured": measure(release, proposal["focus"])}
