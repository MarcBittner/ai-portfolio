"""The shared runtime: the model proposes the next tool, the runtime decides whether it may run."""

import re
import uuid
from collections.abc import Callable

from . import data
from .agents import AGENTS, Agent
from .tools import REGISTRY

SYSTEM = "You pick the next tool. Answer with one name copied exactly from the list. No other words."
Model = Callable[[str, str], str | None]


class Refused(Exception):
    pass


def check(agent: Agent, hospital: str, tool: str, done: set[str], approved: bool = False) -> None:
    """The one gate every tool call passes, whichever agent or product asks."""
    if agent.key not in data.HOSPITALS[hospital]["agents"]:
        raise Refused(f"{data.HOSPITALS[hospital]['name']} has not enabled {agent.name}")
    if tool not in REGISTRY:
        raise Refused(f"'{tool}' is not a registered tool")
    if tool not in (*agent.reads, agent.write):
        raise Refused(f"{agent.name} is not allowed to call {tool}")
    if tool in done:
        raise Refused(f"{tool} already ran")
    missing = [n for n in REGISTRY[tool].needs if n not in done]
    if missing:
        raise Refused(f"{tool} needs {missing[0]} first")
    if REGISTRY[tool].writes and not approved:
        raise Refused(f"{tool} changes records and waits for a person's approval")


def _named(reply: str) -> str:
    found = re.findall(r"[a-z]+(?:_[a-z]+)+", reply.lower())
    return found[0] if found else reply.strip()[:40]


def run(agent_key: str, hospital: str, model: Model, forced_reply: str | None = None) -> dict:
    agent = AGENTS[agent_key]
    result = {"id": uuid.uuid4().hex[:8], "agent": agent_key, "hospital": hospital, "steps": [], "summary": "",
              "status": "blocked", "pending": None, "model_answered": False}
    if agent_key not in data.HOSPITALS[hospital]["agents"]:
        result["summary"] = f"{data.HOSPITALS[hospital]['name']} has not enabled {agent.name}. Nothing was read."
        return result

    seen: dict = {}
    model_up = True
    while len(seen) < len(agent.reads):
        default = next(t for t in agent.reads if t not in seen and all(n in seen for n in REGISTRY[t].needs))
        reply = forced_reply
        forced_reply = None
        left = [t for t in agent.reads if t not in seen]
        if reply is None and model_up and len(left) > 1:
            listed = "\n".join(f"{t}: {REGISTRY[t].description}" for t in left)
            reply = model(SYSTEM, f"{listed}\n\nThe list: {', '.join(left)}\nCopy the name to run first:")
            model_up = reply is not None
            result["model_answered"] = result["model_answered"] or model_up
        only_one = len(agent.reads) - len(seen) == 1
        tool, chosen_by, refused = default, "only one left" if only_one else "runtime", None
        if reply is not None:
            asked = _named(reply)
            try:
                check(agent, hospital, asked, set(seen))
                tool, chosen_by = asked, "model"
            except Refused as why:
                refused = {"asked": asked, "reason": str(why)}
        seen[tool] = REGISTRY[tool].run(hospital, seen)
        result["steps"].append({"tool": tool, "chosen_by": chosen_by, "refused": refused, "output": seen[tool]})

    result["summary"] = agent.summary(seen)
    result["pending"] = {"tool": agent.write, "description": REGISTRY[agent.write].description}
    result["status"] = "waiting for approval"
    return result


def approve(result: dict, approver: str) -> dict:
    if not result["pending"]:
        raise Refused("nothing is waiting for approval")
    tool = result["pending"]["tool"]
    agent = AGENTS[result["agent"]]
    done = {s["tool"] for s in result["steps"]}
    check(agent, result["hospital"], tool, done, approved=True)
    output = REGISTRY[tool].run(result["hospital"], {})
    result["steps"].append({"tool": tool, "chosen_by": approver, "refused": None, "output": output})
    result["pending"] = None
    result["status"] = "done"
    return result
