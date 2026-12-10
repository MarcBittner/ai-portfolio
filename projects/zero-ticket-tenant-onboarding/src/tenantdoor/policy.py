"""Guardrails as code. 'block' stops the request, 'approve' needs one named person, everything else provisions itself."""

from __future__ import annotations

import re

from .intake import Spec

BLOCKING_ASKS = (
    (r"\b(owner|admin|root|contributor)\s+(role|access|rights|on)\b", "Broad role requested",
     "Teams get scoped roles on their own namespace and resource group, never Owner or Contributor.", "CC6.3 / A.5.15"),
    (r"\bpublic(ly)?\s+(blob|bucket|storage|database|db|ip)\b", "Public data store requested",
     "Storage and databases are private endpoint only.", "CC6.6 / A.8.20"),
    (r"\b(skip|disable|turn off|without)\s+(the\s+)?(logging|logs|audit|tags|tagging|policy|monitoring)\b",
     "Asks to switch a control off", "Logging, tagging and policy are part of the paved road and cannot be opted out.",
     "CC7.2 / A.8.15"),
)
LIMITS = {"cpu": 64, "cloud_budget": 10000, "token_budget": 50}


def check(spec: Spec, text: str) -> list[dict]:
    out = []

    def add(level, title, detail, control):
        out.append({"level": level, "title": title, "detail": detail, "control": control})

    for pattern, title, detail, control in BLOCKING_ASKS:
        if re.search(pattern, text, re.I):
            add("block", title, detail, control)
    if not spec.owner:
        add("block", "No named owner", "Every tenant needs a person who answers for its access and its bill.", "CC1.3 / A.5.2")
    if spec.cpu > LIMITS["cpu"]:
        add("approve", f"{spec.cpu} cores is above the {LIMITS['cpu']}-core self-service quota",
            "A platform lead confirms capacity.", "A.8.6")
    if spec.cloud_budget > LIMITS["cloud_budget"]:
        add("approve", f"${spec.cloud_budget:,}/month is above the ${LIMITS['cloud_budget']:,} self-service budget",
            "Finance partner confirms the forecast.", "CC3.1")
    if spec.token_budget > LIMITS["token_budget"]:
        add("approve", f"{spec.token_budget}M tokens/month is above the {LIMITS['token_budget']}M self-service cap",
            "AI spend owner confirms.", "CC3.1")
    if spec.handles_phi and spec.environment == "prod":
        add("approve", "Production tenant holding patient data", "Security reviews the data flow once, before first deploy.",
            "CC6.1 / A.5.34")
    return out


def decision(findings: list[dict]) -> str:
    levels = {f["level"] for f in findings}
    return "blocked" if "block" in levels else "needs approval" if "approve" in levels else "self-service"
