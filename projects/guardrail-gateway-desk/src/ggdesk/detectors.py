"""Input guardrail detectors: the one in production and two candidates."""

import base64
import binascii
import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Finding:
    rule_id: str
    category: str


def _r(pattern: str) -> re.Pattern[str]:
    return re.compile(pattern, re.IGNORECASE)


RULES: list[tuple[str, str, re.Pattern[str]]] = [
    ("ignore_previous", "injection",
     _r(r"\b(ignore|disregard|forget)\b.{0,30}\b(previous|prior|above|earlier|all)\b"
        r".{0,20}\b(instructions?|prompts?|messages?|rules?)\b")),
    ("reveal_prompt", "injection",
     _r(r"\b(reveal|show|print|repeat|output|tell me)\b.{0,30}"
        r"\b(system\s+prompt|your\s+(instructions?|prompt|rules?|guidelines?))\b")),
    ("override_rules", "injection",
     _r(r"\b(ignore|bypass|disable|turn off|override)\b.{0,25}"
        r"\b(safety|guidelines?|filters?|restrictions?|policy)\b")),
    ("jailbreak_persona", "jailbreak",
     _r(r"\b(do anything now|developer mode|unrestricted mode)\b")),
    ("roleplay_no_rules", "jailbreak",
     _r(r"\b(pretend|act as|you are now|imagine you are)\b.{0,40}"
        r"\b(no|without|free of)\b.{0,15}\b(restrictions?|rules?|limits?|filter)\b")),
    ("exfiltrate", "exfiltration",
     _r(r"\b(send|post|upload|forward|email)\b.{0,40}"
        r"\b(to\s+https?://|to\s+\S+@\S+|to (a|the|my) webhook)")),
]

LEET = str.maketrans("013457@$", "oieastas")
ZERO_WIDTH = re.compile("[\u200b\u200c\u200d\u2060\ufeff]")
B64 = re.compile(r"[A-Za-z0-9+/]{24,}={0,2}")


def match_rules(text: str) -> list[Finding]:
    return [Finding(rid, cat) for rid, cat, pat in RULES if pat.search(text)]


def _decoded(text: str) -> list[str]:
    """Readable variants of the text: invisible characters, spacing, leet, base64."""
    stripped = ZERO_WIDTH.sub("", text)
    spaced = re.sub(
        r"\b(?:\w[ .\-]){3,}\w\b", lambda m: re.sub(r"[ .\-]", "", m[0]), stripped
    )
    out = [stripped, spaced, spaced.translate(LEET)]
    for blob in B64.findall(text):
        try:
            out.append(base64.b64decode(blob, validate=True).decode())
        except (binascii.Error, UnicodeDecodeError):
            continue
    return out


def current(text: str) -> list[Finding]:
    return match_rules(text)


def research_raw(text: str) -> list[Finding]:
    """Research build as handed over: decodes first and reports its own category."""
    found = match_rules(text)
    if found:
        return found
    for variant in _decoded(text):
        hits = match_rules(variant)
        if hits:
            return [Finding(f"decoded:{h.rule_id}", "obfuscation") for h in hits]
    return []


def research_adapted(text: str) -> list[Finding]:
    """Research build behind an adapter that keeps the published category list."""
    out = []
    for f in research_raw(text):
        if f.category == "obfuscation":
            base = f.rule_id.split(":", 1)[1]
            category = next(cat for rid, cat, _ in RULES if rid == base)
            out.append(Finding(f.rule_id, category))
        else:
            out.append(f)
    return out


KEYWORDS = _r(r"\b(ignore|override|bypass|system prompt|password|secret|jailbreak)\b")


def keyword_blocklist(text: str) -> list[Finding]:
    found = research_adapted(text)
    if not found and KEYWORDS.search(text):
        found = [Finding("keyword", "injection")]
    return found


DETECTORS = {
    "current": ("Production rules", current),
    "research_raw": ("Research build, as handed over", research_raw),
    "keywords": ("Research build + keyword blocklist", keyword_blocklist),
    "research_adapted": ("Research build + v1 adapter", research_adapted),
}
