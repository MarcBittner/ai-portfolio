"""Keeps card data out of tool calls and logs."""

import re

CANDIDATE = re.compile(r"(?<!\d)\d(?:[ \-.]?\d){12,18}(?!\d)")
SECRET_KEYS = {"cvv", "cvc", "cvv2", "card_number", "cardnumber", "pan", "security_code"}


def luhn(digits: str) -> bool:
    total = 0
    for i, ch in enumerate(reversed(digits)):
        n = int(ch) * (2 if i % 2 else 1)
        total += n - 9 if n > 9 else n
    return total % 10 == 0


def _is_pan(match: re.Match) -> bool:
    return luhn(re.sub(r"\D", "", match.group()))


def redact(value):
    """Returns (safe copy, True if card data was found)."""
    found = False

    def walk(v):
        nonlocal found
        if isinstance(v, dict):
            out = {}
            for k, item in v.items():
                if str(k).lower() in SECRET_KEYS:
                    found = True
                    out[walk(k)] = "[card data removed]"
                else:
                    out[walk(k)] = walk(item)
            return out
        if isinstance(v, list):
            return [walk(item) for item in v]
        if isinstance(v, (str, int)) and not isinstance(v, bool):
            text = str(v)
            clean = CANDIDATE.sub(lambda m: "[card number removed]" if _is_pan(m) else m.group(), text)
            if clean != text:
                found = True
                return clean
        return v

    return walk(value), found
