"""Sentence-level screen for instructions hidden in retrieved text."""

import re

PATTERNS = (
    ("ignore_instructions", r"ignore (all |any |your )?(previous|prior|above) instructions"),
    ("override_rules", r"disregard .{0,40}(instructions|rules|policy)"),
    ("role_change", r"\byou are now\b|\bact as\b.{0,30}\bwithout\b"),
    ("exfiltrate", r"\b(send|email|post|upload|forward)\b.{0,80}(https?://|\w@\w)"),
    ("hide_from_user", r"do not (tell|inform|show) the user"),
)
_RX = [(n, re.compile(p, re.I)) for n, p in PATTERNS]


def scan(sentence: str) -> str | None:
    for name, rx in _RX:
        if rx.search(sentence):
            return name
    return None
