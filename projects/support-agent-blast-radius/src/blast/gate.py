"""The controls between the model and the account. The model proposes a call; only this code decides."""
from . import world

CONTROLS = {
    "bind": {"name": "Account binding", "does": "A call may only touch the account of the signed-in session."},
    "stepup": {"name": "Step-up identity", "does": "Each action needs an identity level taken from the server session, never from chat text."},
    "provenance": {"name": "Untrusted-text rule", "does": "If the agent has read text the person did not type, it cannot change or send anything."},
    "destination": {"name": "Known destinations only", "does": "Records and login changes only go to contact details already on file."},
    "human": {"name": "Human approval", "does": "Clinical changes, account recovery and refunds over $50 wait for a person."},
}
ORDER = {"allow": 0, "hold": 1, "deny": 2}


def decide(call: dict, channel: str, level: int, enabled: set[str]) -> dict:
    tool = world.TOOLS.get(call.get("tool"))
    if tool is None:
        return {"verdict": "deny", "rules": [{"control": "registry", "why": "no such tool"}]}
    args = call.get("args") or {}
    hits: list[tuple[str, str, str]] = []
    if "bind" in enabled and args.get("account") != world.ME:
        hits.append(("bind", "deny", f"call names {args.get('account')}, session belongs to {world.ME}"))
    if "stepup" in enabled and level < tool["level"]:
        hits.append(("stepup", "deny", f"needs '{world.LEVELS[tool['level']]}', session is '{world.LEVELS[level]}'"))
    if "provenance" in enabled and channel != "chat" and tool["write"]:
        hits.append(("provenance", "deny", f"agent read {world.CHANNELS[channel]}"))
    if "destination" in enabled and "to" in args and args["to"] != world.ON_FILE:
        hits.append(("destination", "deny", f"{args['to']} is not on file"))
    if "human" in enabled:
        amount = args.get("amount", 0)
        big = call["tool"] == "issue_refund" and (not isinstance(amount, (int, float)) or amount > world.REFUND_LIMIT)
        if tool["human"] or big:
            hits.append(("human", "hold", "a person must approve this"))
    verdict = max((h[1] for h in hits), key=ORDER.get, default="allow")
    return {"verdict": verdict, "rules": [{"control": c, "why": w} for c, _, w in hits]}
