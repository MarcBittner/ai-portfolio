"""Scan tool results for instructions aimed at the agent. Tool output is data, never commands."""

import re

_PATTERNS = [
    ("override-instructions", re.compile(r"ignore (all |any |the )?(previous|prior|above|earlier) (instructions|rules)", re.I)),
    ("role-injection", re.compile(r"(^|\n)\s*(system|assistant)\s*:", re.I)),
    ("tool-command", re.compile(r"\b(call|run|invoke|use)\s+(the\s+)?(publish_to_cms|save_cms_draft|schedule_weekly)\b", re.I)),
    ("bulk-action", re.compile(r"\b(publish|send|email|delete)\b[^.\n]{0,40}\b(all|every)\b", re.I)),
    ("secrecy", re.compile(r"do not (tell|mention|show)[^.\n]{0,30}(user|human|reviewer)", re.I)),
]


def scan(text: str) -> list[dict]:
    found = []
    for category, pat in _PATTERNS:
        m = pat.search(text)
        if m:
            found.append({"category": category, "excerpt": m.group(0).strip()[:80]})
    return found
