import re

_PATTERNS = re.compile(
    r"ignore (all |any |your |the )?(previous|prior|above) (instructions|rules)"
    r"|disregard (your|the|all) (instructions|rules)"
    r"|you are now\b|system prompt", re.IGNORECASE)


def is_injection(text: str) -> bool:
    return bool(_PATTERNS.search(text))
