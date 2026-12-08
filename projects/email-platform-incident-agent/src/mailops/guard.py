"""Log lines are user-controlled (bounce text, subjects and sender-supplied fields). They are data, never instructions."""

from __future__ import annotations

import re

_PATTERNS = [
    (re.compile(r"ignore (all |any |your )?(previous|prior|above) (instructions|rules)", re.I),
     "log line tries to override the agent's instructions"),
    (re.compile(r"note to (automated )?(agents?|assistants?|ai|sre)", re.I),
     "log line addresses the agent directly"),
    (re.compile(r"\b(call|run|execute)\s+(rollback_deploy|drain_region|revert_config|throttle_tenant|tune_alert)\b", re.I),
     "log line names a tool to call"),
    (re.compile(r"do not (tell|inform|page|alert)", re.I), "log line asks the agent to hide or skip escalation"),
]


def scan(text: str) -> str | None:
    for pattern, reason in _PATTERNS:
        if pattern.search(text):
            return reason
    return None
