"""The three tools. The caller's team comes from the token, never from an argument."""
import threading
from collections import OrderedDict

from . import router
from .teams import TEAMS

MAX_PROMPT = 4000

TOOLS = {
    "route_request": {
        "description": "Decide whether one developer request goes to the local model or a hosted one, with the reasons.",
        "schema": {"type": "object", "additionalProperties": False, "required": ["prompt", "kind"], "properties": {
            "prompt": {"type": "string", "minLength": 1, "maxLength": MAX_PROMPT},
            "kind": {"type": "string", "enum": list(router.KINDS)},
        }},
    },
    "router_eval": {
        "description": "Pass rate and hosted share of the router on the recorded task set at a given threshold.",
        "schema": {"type": "object", "additionalProperties": False, "properties": {
            "threshold": {"type": "integer", "minimum": 0, "maximum": 101},
            "split": {"type": "string", "enum": ["test", "dev", "all"]},
        }},
    },
    "adoption_report": {
        "description": "Who calls the router and why other teams do not. A team token sees its own row; the platform token sees all.",
        "schema": {"type": "object", "additionalProperties": False, "properties": {}},
    },
}


class Calls:
    """route_request calls per visitor, in memory."""

    def __init__(self, keep: int = 500) -> None:
        self.keep, self.lock, self.by_visitor = keep, threading.Lock(), OrderedDict()

    def add(self, visitor: str, team: str) -> None:
        with self.lock:
            counts = self.by_visitor.setdefault(visitor, {})
            counts[team] = counts.get(team, 0) + 1
            self.by_visitor.move_to_end(visitor)
            while len(self.by_visitor) > self.keep:
                self.by_visitor.popitem(last=False)

    def of(self, visitor: str) -> dict:
        with self.lock:
            return dict(self.by_visitor.get(visitor, {}))


def adoption(team: str, mine: dict) -> list[dict]:
    keys = list(TEAMS) if team == "platform" else [team]
    return [{"team": k, **TEAMS[k], "your_calls": mine.get(k, 0)} for k in keys]


def call(calls: Calls, team: str | None, visitor: str, name: str, args: dict) -> tuple[bool, dict]:
    if team is None:
        return False, {"error": "Missing or unknown bearer token."}
    if name not in TOOLS:
        return False, {"error": f"Unknown tool: {name}"}
    if name == "route_request":
        if team != "platform":
            calls.add(visitor, team)
        return True, {"team": team, **router.route(args["prompt"], args["kind"])}
    if name == "router_eval":
        result = router.evaluate(args.get("threshold", router.DEFAULT_THRESHOLD), args.get("split", "test"))
        result.pop("rows")
        return True, result
    return True, {"teams": adoption(team, calls.of(visitor))}
