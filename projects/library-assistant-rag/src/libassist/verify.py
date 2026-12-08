"""Checks a narration against what code retrieved and computed."""

import re

from libassist.text import NUMBER, norm_number, numbers

_CITE = re.compile(r"\[(d\d+)\]")


def check(text: str, retrieved: list[str], allowed_text: str, question: str) -> dict:
    cited = _CITE.findall(text)
    valid = [c for c in dict.fromkeys(cited) if c in retrieved]
    dropped = [c for c in dict.fromkeys(cited) if c not in retrieved]
    body = _CITE.sub("", text)
    allowed = numbers(allowed_text) | numbers(question)
    stated = [norm_number(n) for n in NUMBER.findall(body)]
    bad = [n for n in dict.fromkeys(stated) if n not in allowed]
    ok = [n for n in dict.fromkeys(stated) if n in allowed]
    clean = text
    for d in dropped:
        clean = clean.replace(f"[{d}]", "")
    return {"cited": valid, "dropped": dropped, "numbers_ok": ok, "numbers_bad": bad,
            "text": re.sub(r"\s{2,}", " ", clean).strip(),
            "passed": bool(valid) and not bad}
