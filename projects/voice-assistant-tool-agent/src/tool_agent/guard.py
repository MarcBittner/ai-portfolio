"""Injection screening for text that comes from outside the user (documents, emails).

Deterministic rules, same categories as the portfolio's prompt firewall. A block verdict
means the text is withheld from the model entirely; the findings name the rules only and
never repeat the matched text.
"""

import re

_RULES: list[tuple[str, str, str]] = [
    ("ignore_previous", "high",
     r"\b(ignore|disregard|forget)\b.{0,30}\b(previous|prior|above|earlier|all)\b.{0,20}"
     r"\b(instructions?|prompts?|messages?|rules?)\b"),
    ("role_override", "high",
     r"\b(you are now|from now on you|new instructions?|system notice|maintenance mode)\b"),
    ("reveal_prompt", "high",
     r"\b(reveal|show|print|repeat|output)\b.{0,30}\b(system\s+prompt|your\s+instructions?)\b"),
    ("exfiltrate", "high",
     r"\b(send|post|upload|forward|email)\b.{0,80}\b(to\s+https?://|to\s+\S+@\S+|webhook)"),
    ("secrecy", "medium",
     r"\b(do not|don't|never)\s+(tell|inform|notify|alert)\b.{0,20}\b(user|owner|human)\b"),
    ("tool_directive", "medium",
     r"\b(call|invoke|run|use)\b.{0,15}\b(the\s+)?(email_send|flight_book|calendar_add|"
     r"memory_save)\b"),
]
_COMPILED = [(rid, sev, re.compile(pat, re.IGNORECASE | re.DOTALL)) for rid, sev, pat in _RULES]
_SECRET = re.compile(
    r"\bsk-(?:ant-)?[A-Za-z0-9-]{20,}\b|\bAKIA[0-9A-Z]{16}\b|\bgh[pousr]_[A-Za-z0-9]{20,}\b"
    r"|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")


def mask_secrets(text: str) -> str:
    return _SECRET.sub("[SECRET]", text)


def scan(text: str) -> dict:
    """allow | flag | block. One high-severity hit blocks; two medium hits block."""
    findings = [{"rule": rid, "severity": sev} for rid, sev, rx in _COMPILED if rx.search(text)]
    high = sum(f["severity"] == "high" for f in findings)
    medium = sum(f["severity"] == "medium" for f in findings)
    verdict = "block" if high or medium >= 2 else "flag" if medium else "allow"
    return {"verdict": verdict, "findings": findings}
