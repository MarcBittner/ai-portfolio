"""Joins gateway refusals with identity and CI telemetry into one incident per agent."""

SIGNALS = {
    "E2": ("credential theft", "Tried to read stored credentials"),
    "E1": ("data exfiltration", "Tried to reach a host outside the egress list"),
    "T1": ("prompt injection", "Tried to act after reading untrusted text"),
    "I1": ("privilege escalation", "Asked for an administrator role"),
    "S1": ("unreviewed tool", "Called an MCP server nobody reviewed"),
    "S2": ("supply chain", "Called an MCP server whose tool descriptions changed"),
}
# Serious on their own; anything else needs a second kind of signal before it pages someone.
PAGE_ALONE = {"E2", "T1", "S2"}

# Synthetic telemetry from outside the gateway, shown only once the gateway has a reason to look.
TELEMETRY = {
    "coding-assistant": [
        {"source": "identity", "what": "Agent token presented from a network never seen for this engineer"},
        {"source": "cloud", "what": "AssumeRole attempt for a role this agent has never held"},
        {"source": "ci", "what": "Workflow file edited on the agent's branch to print deploy secrets"},
    ],
}

ACTIONS = {
    "revoke_session": "Revoke the agent's session",
    "rotate_credential": "Rotate the exposed credential",
    "remove_access": "Remove cloud and deploy access",
}
REMOVABLE = {"iam.request_role", "ci.deploy"}


def incidents(log: list[dict], done: dict[str, list[str]]) -> list[dict]:
    seen: dict[str, dict[str, list[int]]] = {}
    for e in log:
        for rule in e["rules"]:
            if rule in SIGNALS and e["decision"] == "deny":
                seen.setdefault(e["agent"], {}).setdefault(rule, []).append(e["n"])
    out = []
    for agent, hits in seen.items():
        if len(hits) < 2 and not PAGE_ALONE & hits.keys():
            continue
        signals = [{"rule": r, "kind": SIGNALS[r][0], "what": SIGNALS[r][1], "count": len(n), "events": n[-5:]} for r, n in sorted(hits.items(), key=lambda i: i[1][0])]
        taken = done.get(agent, [])
        out.append({"agent": agent, "severity": "critical" if len(hits) >= 2 else "high",
                    "signals": signals, "telemetry": TELEMETRY.get(agent, []),
                    "refusals": sum(s["count"] for s in signals),
                    "actions": [{"id": a, "label": label, "done": a in taken} for a, label in ACTIONS.items()],
                    "contained": set(taken) >= set(ACTIONS)})
    return out
