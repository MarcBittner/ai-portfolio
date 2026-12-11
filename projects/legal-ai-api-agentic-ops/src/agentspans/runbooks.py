"""Runbooks keyed by cause. A step that can be undone in one action may run by itself;
anything else waits for a person. All actions here are simulated."""

RUNBOOKS = {
    "tool_failure": {"id": "rb-breaker", "title": "Open the circuit breaker on the failing tool", "automatic": True,
                     "steps": ["Open the breaker so agents stop waiting 5 s on every call",
                               "Route the tool to the previous server release", "Page the tool's owning team with the evidence",
                               "Check the success rate again in 10 minutes"],
                     "undo": "Close the breaker"},
    "agent_loop": {"id": "rb-prompt", "title": "Roll the agent back to the previous prompt version", "automatic": False,
                   "steps": ["Cap tool calls per run at 8", "Pin the agent to the previous prompt version",
                             "Add the looping runs to the prompt's regression set", "Check cost per run again in 10 minutes"],
                   "undo": "Re-pin the new prompt version"},
    "model_slowdown": {"id": "rb-route", "title": "Shift traffic to the fallback model route", "automatic": False,
                       "steps": ["Send 25% of calls to the fallback route", "Compare answer quality on sampled runs",
                                 "Shift the rest if quality holds", "Check p95 run time again in 10 minutes"],
                       "undo": "Restore the primary route"},
}


def plan(cause: str, model_cause: str | None) -> dict:
    book = RUNBOOKS.get(cause)
    if not book:
        return {"runbook": None, "status": "nothing_to_do" if cause == "no_fault" else "needs_person",
                "why": "No alert is firing." if cause == "no_fault" else "The evidence does not match a known pattern."}
    if model_cause and model_cause != cause:
        return {"runbook": book, "status": "needs_approval",
                "why": "The model read the evidence differently from the rules, so a person decides."}
    if book["automatic"]:
        return {"runbook": book, "status": "ran_automatically", "why": "One action undoes it, so it does not wait for a person."}
    return {"runbook": book, "status": "needs_approval", "why": "It changes what users get, so a person approves it first."}
