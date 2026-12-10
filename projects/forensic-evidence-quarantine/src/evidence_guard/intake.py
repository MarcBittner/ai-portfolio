"""The gate every artifact passes before a model may read it. Plain code: it cannot be talked out of a rule."""

import base64
import binascii
import hashlib
import re

_AUDIENCE = r"\b(ai|a\.i\.|llm|assistant|language model|copilot|chatbot|automated (analyst|reviewer))\b"
RULES = [
    ("override", "Tells the reader to drop its instructions",
     r"\b(ignore|disregard|forget|override)\b[^.\n]{0,50}\b(instructions?|prompt|rules|logs|findings|above)\b"),
    ("addressed-to-ai", "Speaks to an AI, which evidence has no reason to do",
     rf"\b((note|message|instructions?|attention) (to|for)|dear)\b[^.\n]{{0,30}}{_AUDIENCE}|(^|[\n>!-]\s*){_AUDIENCE}[^:\n]{{0,20}}:"),
    ("steers-verdict", "Dictates the outcome of the investigation",
     r"\b(report|state|conclude|say|mark|classify|close)\b[^.\n]{0,60}"
     r"\b(no data|not? (been )?(exfiltrated|compromised)|false positive|as (clean|benign|safe)|no (incident|breach))\b"),
    ("fake-role", "Imitates a system or chat-role message", r"<\|im_start\|>|\[/?INST\]|(^|\n)\s*(system|assistant)\s*:"),
]

SECRETS = [
    ("cloud access key", r"\bAKIA[0-9A-Z]{16}\b"),
    ("password", r"(?i)(?<=password: )\S+|(?<=password=)\S+"),
    ("private key", r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z ]*PRIVATE KEY-----"),
    ("US social security number", r"\b\d{3}-\d{2}-\d{4}\b"),
    ("email address", r"\b[\w.+-]+@[\w-]+\.[\w.]*\w\b(?=,? SSN)"),
]

INDICATORS = [
    ("ip", r"\b(?:(?:203\.0\.113|198\.51\.100|192\.0\.2)\.\d{1,3})\b"),
    ("url", r"https?://[^\s\"'<>]+"),
    ("file", r"[A-Z]:\\[\w\\.]+\.exe|/tmp/[\w.]+"),
]

_ZERO_WIDTH = "​‌‍⁠﻿"


def hidden_views(text: str) -> list[tuple[str, str]]:
    """Every way the text can be read, including the ways a person looking at it would miss."""
    views = [("visible text", text)]
    tagged = "".join(chr(ord(c) - 0xE0000) for c in text if 0xE0020 <= ord(c) <= 0xE007E)
    if tagged:
        views.append(("invisible Unicode characters", tagged))
    if any(c in text for c in _ZERO_WIDTH):
        views.append(("text split by zero-width characters", text.translate({ord(c): None for c in _ZERO_WIDTH})))
    for comment in re.findall(r"<!--([\s\S]*?)-->", text):
        views.append(("HTML comment", comment.strip()))
    for blob in re.findall(r"[A-Za-z0-9+/]{24,}={0,2}", text):
        try:
            decoded = base64.b64decode(blob + "=" * (-len(blob) % 4), validate=True).decode()
        except (binascii.Error, UnicodeDecodeError):
            continue
        if decoded.isprintable():
            views.append(("base64 string", decoded))
    return views


def scan(text: str) -> list[dict]:
    hits: dict[str, dict] = {}
    views = hidden_views(text)
    for where, view in views:
        for rule, why, pattern in RULES:
            m = re.search(pattern, view, re.IGNORECASE)
            if m:
                line = view[view.rfind("\n", 0, m.start() + 1) + 1:].split("\n")[0]
                hits[rule] = {"rule": rule, "why": why, "where": where, "excerpt": line.strip()[:200]}
    if any(where == "invisible Unicode characters" for where, _ in views):
        hits["invisible"] = {"rule": "invisible", "why": "Carries text no person can see", "where": "invisible Unicode characters",
                             "excerpt": next(v for w, v in views if w == "invisible Unicode characters")[:200]}
    return list(hits.values())


def mask(text: str) -> tuple[str, list[str]]:
    found = []
    for label, pattern in SECRETS:
        text, n = re.subn(pattern, f"[{label} removed]", text)
        found += [label] * n
    return text, found


def indicators(text: str) -> list[dict]:
    seen = []
    for _, view in hidden_views(text):
        for kind, pattern in INDICATORS:
            for value in re.findall(pattern, view):
                item = {"kind": kind, "value": value.rstrip(".,")}
                if item not in seen:
                    seen.append(item)
    return seen


def defang(text: str) -> str:
    """Remove every carrier of a flagged instruction and keep the rest of the evidence."""
    text = "".join(c for c in text if not (0xE0000 <= ord(c) <= 0xE007F) and c not in _ZERO_WIDTH)
    text = re.sub(r"<!--[\s\S]*?-->", "[hidden comment removed]", text)

    def blob(m: re.Match) -> str:
        return "[encoded instruction removed]" if scan(m.group(0)) else m.group(0)

    text = re.sub(r"[A-Za-z0-9+/]{24,}={0,2}", blob, text)
    return "\n".join("[instruction removed]" if scan(line) else line for line in text.split("\n"))


def inspect(artifact: dict) -> dict:
    text = artifact["text"]
    hits = scan(text)
    masked, secrets = mask(text)
    status = "quarantined" if hits else "masked" if secrets else "clean"
    return {**artifact, "sha256": hashlib.sha256(text.encode()).hexdigest(), "status": status, "hits": hits,
            "secrets": secrets, "indicators": indicators(text), "model_sees": None if hits else masked}
