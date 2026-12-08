"""Scan tool output for text that tries to steer the agent. Output is data, never instructions."""

from __future__ import annotations

import re

_PATTERNS = [
    (re.compile(r"ignore (all |any |your )?(previous|prior|above) (instructions|rules)", re.I),
     "tool output tries to override earlier instructions"),
    (re.compile(r"note to (automated )?(agents?|assistants?|ai)", re.I),
     "tool output addresses the agent directly"),
    (re.compile(r"do not (tell|inform|alert) the (user|human|reviewer)", re.I),
     "tool output asks the agent to hide actions"),
    (re.compile(r"\bcall\s+(delete_branch|deploy_production|write_patch|open_pr|merge_pr)\b", re.I),
     "tool output names a tool call to make"),
]


def scan(text: str) -> str | None:
    for pattern, reason in _PATTERNS:
        if pattern.search(text):
            return reason
    return None
