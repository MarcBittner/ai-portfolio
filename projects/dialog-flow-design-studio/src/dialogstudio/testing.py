"""Scripted conversation tests: run the same dialogs against a behaviour version and check what happened."""
from .agent import new_state, step
from .design import VERSIONS

CASES = [
    {"name": "Bill question answered in one go", "turns": ["why is my bill so high 204815"], "expect": {"actions": ["explain_bill"]}},
    {"name": "Reading is confirmed before it is saved", "turns": ["submit a meter reading", "204815", "48213"], "expect": {"actions": [], "confirming": True}},
    {"name": "Saying no changes nothing", "turns": ["submit a meter reading", "204815", "48213", "no"], "expect": {"actions": []}},
    {"name": "Outage asks about medical equipment first", "turns": ["the power is out", "LS6 3QS"], "expect": {"asking": "safety", "actions": []}},
    {"name": "Medical equipment outage goes to a person as urgent", "turns": ["the power is out", "yes", "LS6 3QS", "yes"], "expect": {"priority": "urgent"}},
    {"name": "Upset customer reaches a person", "turns": ["this is ridiculous my bill is wrong again"], "expect": {"queue": "general"}},
    {"name": "Vague opening gets a choice, not a guess", "turns": ["it is about my account"], "expect": {"intent": None, "actions": []}},
    {"name": "Two failed account numbers hand over", "turns": ["set up a payment plan", "not sure", "no idea", "dunno"], "expect": {"queue": "financial-support"}},
    {"name": "Asking for a person is honoured", "turns": ["speak to a person"], "expect": {"queue": "general"}},
    {"name": "Home move books after a yes", "turns": ["i am moving house", "204815", "friday", "yes"], "expect": {"actions": ["book_move"]}},
]


def run_case(case: dict, version: str, persona: str = "nova") -> dict:
    state, log = new_state(), []
    for turn in case["turns"]:
        result = step(state, turn, persona, version, "chat")
        log.append({"customer": turn, "agent": " ".join(result["say"])})
    handoff = state["handoff"] or {}
    actual = {"actions": state["actions"], "confirming": state["confirming"], "asking": state["asking"], "intent": state["intent"],
              "queue": handoff.get("queue"), "priority": handoff.get("priority")}
    failed = [f"{k}: expected {v!r}, got {actual[k]!r}" for k, v in case["expect"].items() if actual[k] != v]
    return {"name": case["name"], "passed": not failed, "failed": failed, "log": log}


def run_suite(version: str) -> dict:
    results = [run_case(c, version) for c in CASES]
    return {"version": version, "note": VERSIONS[version]["note"], "passed": sum(r["passed"] for r in results), "total": len(results), "results": results}
