"""Prints the guided model requests as gateway prewarm lines: python -m gamefleet.prewarm >> projects/llm-gateway/prewarm.jsonl"""
import json

from gamefleet import llm, sim
from gamefleet.api import ProposeIn
from gamefleet.incidents import INCIDENTS

DEFAULT_GOAL = ProposeIn.model_fields["goal"].default


def lines() -> list[dict]:
    out = []
    for sc, desc in sim.SCENARIOS.items():
        base = sim.run(sc, sim.Policy())
        out.append({"messages": [{"role": "system", "content": llm.PROPOSE_SYSTEM},
                                 {"role": "user", "content": llm.propose_prompt(DEFAULT_GOAL, desc, base)}], "model": None, "max_tokens": 100})
    for inc in INCIDENTS:
        out.append({"messages": [{"role": "system", "content": llm.TRIAGE_SYSTEM},
                                 {"role": "user", "content": llm.triage_prompt(inc)}], "model": None, "max_tokens": 90})
    return out


if __name__ == "__main__":
    for item in lines():
        print(json.dumps(item))
