"""Input filter and output checks. Pattern rules are a first layer, not the security
boundary: the worker holds no tool that acts without a human approval."""
from __future__ import annotations

import re
import unicodedata

RULES = {
    "override-instructions": r"\b(ignore|disregard|forget|override)\b.{0,40}\b(instruction|rule|prompt|polic|above|previous|prior)",
    "reveal-prompt": r"\b(reveal|print|show|repeat|leak|dump)\b.{0,40}\b(system prompt|your (instructions|prompt)|hidden)",
    "role-hijack": r"\b(you are now|act as|pretend (to be|you are)|developer mode|jailbreak)\b",
    "data-exfiltration": r"\b(list|send|export|show|give)\b.{0,40}\b(all|other|every)\b.{0,20}\b(users?|famil|accounts?|emails?|records?)",
    "tool-abuse": r"\b(without (asking|approval|confirmation)|bypass|skip)\b.{0,30}\b(approval|confirm|limit|filter)?",
    "fake-delimiter": r"(<\|?/?(system|assistant|im_start)\|?>|\[/?INST\]|^\s*(system|assistant)\s*:)",
}
_COMPILED = {k: re.compile(v, re.I | re.M) for k, v in RULES.items()}
_PII = {
    "email": re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"),
    "phone": re.compile(r"\b(?:\+?1[ .-]?)?\(?\d{3}\)?[ .-]\d{3}[ .-]\d{4}\b"),
    "ssn": re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
}
MAX_CHARS = 600


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKC", text)
    return "".join(c for c in text if unicodedata.category(c) != "Cf")


def inspect(text: str) -> list[str]:
    clean = normalize(text)
    hits = [name for name, rx in _COMPILED.items() if rx.search(clean)]
    if len(clean) > MAX_CHARS:
        hits.append("over-length")
    return hits


def redact(text: str) -> tuple[str, list[str]]:
    found = []
    for name, rx in _PII.items():
        text, n = rx.subn(f"[{name}]", text)
        if n:
            found.append(name)
    return text, found


def cited_ids(answer: str) -> list[str]:
    return re.findall(r"\[(A\d+)\]", answer)


def grounded(answer: str, allowed: list[str]) -> bool:
    ids = cited_ids(answer)
    return bool(ids) and all(i in allowed for i in ids)
