"""Diagnosis. Rules decide from the trace; the model gives a second opinion that code checks."""

import re

from . import llm

LAYERS = ["identity", "infrastructure", "integration", "orchestration", "ai"]

RULES = {
    "unknown_kid": ("key_rotation", "The IdP signs with a key the agent has not cached.",
                    "Refresh the key set on an unknown key id and trust the new key."),
    "no_scopes": ("claim_rename", "The groups claim the agent reads is no longer in the token.",
                  "Point the claim mapping at the claim the IdP now sends."),
    "egress_denied": ("egress_block", "A network policy blocks a host the agent needs.",
                      "Add the host to the egress allow list."),
    "http_400": ("schema_drift", "The CRM request contract changed.",
                 "Send the field name the CRM now expects."),
    "timeout": ("slow_warehouse", "The warehouse is slower than the tool timeout.",
                "Raise the timeout to cover p95 and ask the data team about the query."),
    "max_steps": ("step_budget", "The step limit is below what this workflow needs.",
                  "Raise max_steps to 6."),
    "truncated_result": ("truncation", "Tool output is cut before the model sees it.",
                         "Raise the tool result limit."),
}

SYSTEM = (
    "You debug a deployed AI agent. Which layer failed? Reply with ONLY one word: "
    "identity, infrastructure, integration, orchestration or ai."
)


def diagnose(result: dict, use_model: bool = False, visitor: str = "") -> dict:
    failure = result["failure"]
    if failure is None:
        return {"verdict": "healthy"}
    failed = result["spans"][-1]
    rule = RULES.get(failure["code"])
    out = {"evidence": failed["id"], "layer": failure["layer"], "detail": failure["detail"]}
    if rule is None:
        out |= {"verdict": "unknown", "cause": "No rule matches this failure.",
                "fix": "Escalate to engineering with the trace; do not guess a change.",
                "fault": None}
    else:
        out |= {"verdict": "diagnosed", "fault": rule[0], "cause": rule[1], "fix": rule[2]}
    if use_model:
        reply = llm.chat(SYSTEM, f"Error: {failure['detail']}\nLayer:", max_tokens=8,
                         visitor=visitor)
        if reply:
            word = re.search("|".join(LAYERS), reply.text.lower())
            guess = word.group(0) if word else None
            out["second_opinion"] = {
                "layer": guess, "raw": reply.text.strip()[:40], "label": reply.label,
                "agrees": guess == failure["layer"],
            }
    return out


def apply_fix(cfg: dict, fault: str) -> dict:
    cfg = dict(cfg)
    if fault == "key_rotation":
        cfg["trusted_kids"] = [*cfg["trusted_kids"], cfg["idp_signing_kid"]]
    elif fault == "claim_rename":
        cfg["groups_claim"] = cfg["idp_groups_claim"]
    elif fault == "egress_block":
        cfg["egress"] = [*cfg["egress"], cfg["model_endpoint"]]
    elif fault == "schema_drift":
        cfg["crm_id_field"] = cfg["crm_expects_field"]
    elif fault == "slow_warehouse":
        cfg["warehouse_timeout_ms"] = cfg["warehouse_latency_ms"] + 1000
    elif fault == "step_budget":
        cfg["max_steps"] = 6
    elif fault == "truncation":
        cfg["tool_result_limit"] = 2000
    return cfg
