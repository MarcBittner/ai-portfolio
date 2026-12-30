"""The hook inventory per runtime and the two decision records, built from the choices on the page."""

from .decide import DEPENDENCIES

RUNTIMES = {
    "messages_api": {
        "label": "Messages API, your own loop",
        "loop": "Your code runs the tool loop.",
        "hooks": [("Session start", "Your server, when it opens the conversation", True),
                  ("Before each tool call", "Your loop, between the model's request and the run", True),
                  ("Checkout decision", "Your checkout service", True)],
        "cost": "You write and run the loop, retries and state yourself.",
    },
    "agent_sdk": {
        "label": "Agent SDK",
        "loop": "The SDK runs the loop inside your process.",
        "hooks": [("Session start", "Your server, when it starts the agent", True),
                  ("Before each tool call", "A pre-tool hook or permission callback in your process", True),
                  ("Checkout decision", "Your checkout service", True)],
        "cost": "Less loop code; your controls depend on the hooks the SDK offers.",
    },
    "managed_agents": {
        "label": "Managed Agents, hosted loop",
        "loop": "The loop runs on the vendor's side.",
        "hooks": [("Session start", "Your gateway, on the first call of the session", True),
                  ("Before each tool call", "Only where the platform calls you; do not rely on it for trust", False),
                  ("Checkout decision", "A verifier at your gateway, then your checkout service", True)],
        "cost": "Least to run; every control has to sit where calls reach you.",
    },
}


def records(runtime: str, policy: dict) -> str:
    r = RUNTIMES[runtime]
    hosted = runtime == "managed_agents"
    others = [v["label"] for k, v in RUNTIMES.items() if k != runtime]
    inventory = "\n".join(f"- {name}: {where}{'' if ours else ' (partial)'}" for name, where, ours in r["hooks"])
    failing = "\n".join(f"- {label}: fail {policy.get(dep, 'closed')}" for dep, label in DEPENDENCIES.items())
    opened = [label.lower() for dep, label in DEPENDENCIES.items() if policy.get(dep) == "open"]
    where = "the decision lives in the checkout service; the loop only calls it"
    if hosted:
        where = "a verifier at the gateway in front of the merchant tools"
    cost = "every outage stops or confirms the order, so sales are lost while a dependency is down."
    if opened:
        cost = f"accepted risk while down: {', '.join(opened)}."
    return f"""ADR 1: Primary runtime
Status: proposed
Context: a shopping agent asks a merchant to check out. Trust must not depend on what the model says.
Decision: {r['label']}. {r['loop']}
Considered: {'; '.join(others)}.
Consequences: {r['cost']}

ADR 2: Integration
Status: proposed
Decision: {where}. No prompt text is part of the control.
Hook points:
{inventory}
When a dependency is down:
{failing}
Consequences: {cost}
"""
