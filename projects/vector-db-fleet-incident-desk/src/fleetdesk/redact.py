"""Scrub secrets and personal data before any text reaches a model or the page."""
import re

RULES = (
    ("jwt", re.compile(r"eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+")),
    ("aws_key", re.compile(r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b")),
    ("secret_kv", re.compile(r"(?i)\b(password|passwd|secret|api[_-]?key|token)=\S+")),
    ("email", re.compile(r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b")),
)


def redact(text: str) -> tuple[str, dict[str, int]]:
    counts: dict[str, int] = {}
    for name, rx in RULES:
        def sub(m, name=name):
            counts[name] = counts.get(name, 0) + 1
            if name == "secret_kv":
                return f"{m.group(1)}=[REDACTED:{name}]"
            return f"[REDACTED:{name}]"
        text = rx.sub(sub, text)
    return text, counts
