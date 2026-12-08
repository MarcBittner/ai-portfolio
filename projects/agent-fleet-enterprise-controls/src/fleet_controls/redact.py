"""Secret and PII redaction for agent transcripts.

Deterministic: regex patterns, checksum validation (Luhn) and a value check
for generic ``key = value`` assignments so references such as
``os.environ["API_KEY"]`` or a commit SHA are left alone. Earlier patterns
claim their characters first.
"""

import math
import re
from dataclasses import dataclass

_FLAGS = re.IGNORECASE


@dataclass(frozen=True)
class Detection:
    type: str
    start: int
    end: int


def _entropy(s: str) -> float:
    return -sum(s.count(c) / len(s) * math.log2(s.count(c) / len(s)) for c in set(s))


def _luhn(digits: str) -> bool:
    total = 0
    for i, ch in enumerate(reversed(digits)):
        d = int(ch) * (2 if i % 2 else 1)
        total += d - 9 if d > 9 else d
    return total % 10 == 0


def _assigned_ok(v: str) -> bool:
    if len(v) < 8 or v[0] in "$%{<(" or any(c in v for c in "()[]"):
        return False
    if re.fullmatch(r"[a-z_/.-]+", v) or set(v) <= set("*xX#."):
        return False
    return v.lower() not in {"redacted", "changeme", "undefined", "password"} and _entropy(v) >= 2.8


def _card_ok(v: str) -> bool:
    d = re.sub(r"[ -]", "", v)
    return 13 <= len(d) <= 19 and _luhn(d)


# (type, pattern, capture group to redact, validator)
_PATTERNS: list[tuple[str, re.Pattern[str], int, object]] = [
    ("PRIVATE_KEY", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----(?:[\s\S]*?-----END [A-Z ]*PRIVATE KEY-----)?"), 0, None),
    ("AWS_ACCESS_KEY", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"), 0, None),
    ("AWS_SECRET_KEY", re.compile(r"aws_secret_access_key\s*[=:]\s*[\"']?([A-Za-z0-9/+=]{40})\b", _FLAGS), 1, None),
    ("GITHUB_TOKEN", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{50,})\b"), 0, None),
    ("SLACK_TOKEN", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b"), 0, None),
    ("JWT", re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b"), 0, None),
    ("BEARER_TOKEN", re.compile(r"\bbearer\s+([A-Za-z0-9._~+/-]{16,}=*)", _FLAGS), 1, None),
    ("URL_CREDENTIAL", re.compile(r"\b[a-z][a-z0-9+.-]*://[^\s:/@]+:([^\s@/]{3,})@", _FLAGS), 1, None),
    (
        "SECRET_ASSIGNMENT",
        re.compile(
            r"\b[\w.-]*(?:password|passwd|secret|token|api[_-]?key|private[_-]?key)[\w.-]*"
            r"\s*[=:]\s*[\"']?([^\s\"'&,;]{8,})",
            _FLAGS,
        ),
        1,
        _assigned_ok,
    ),
    ("EMAIL", re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"), 0, None),
    ("CREDIT_CARD", re.compile(r"\b(?:\d[ -]?){12,18}\d\b"), 0, _card_ok),
]

PII_TYPES = {"EMAIL", "CREDIT_CARD"}
TYPE_NAMES = [t for t, *_ in _PATTERNS]


def detect(text: str) -> list[Detection]:
    claimed: list[tuple[int, int]] = []
    found: list[Detection] = []
    for name, pattern, group, validate in _PATTERNS:
        for m in pattern.finditer(text):
            start, end = m.span(group)
            if start < 0 or (validate and not validate(m.group(group))):
                continue
            if any(start < ce and end > cs for cs, ce in claimed):
                continue
            claimed.append((start, end))
            found.append(Detection(name, start, end))
    return sorted(found, key=lambda d: d.start)


def redact(text: str) -> tuple[str, list[Detection]]:
    found = detect(text)
    out, pos = [], 0
    for d in found:
        out.append(text[pos : d.start])
        out.append(f"[REDACTED:{d.type}]")
        pos = d.end
    out.append(text[pos:])
    return "".join(out), found
