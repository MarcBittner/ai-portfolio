"""Checks a narration against what code retrieved and computed. A small model
often writes a bare id (d03) or [03] instead of [d03]; all count as a citation. If it
cites nothing valid, code attaches the top retrieved article and says so."""

import re

from libassist.text import NUMBER, norm_number, numbers

_CITE = re.compile(r"\[?\b(d\d{2})\b\]?")


def check(text: str, retrieved: list[str], allowed_text: str, question: str) -> dict:
    text = re.sub(r"\[(\d{2})\]", r"[d\1]", text)
    cited = _CITE.findall(text)
    valid = [c for c in dict.fromkeys(cited) if c in retrieved]
    dropped = [c for c in dict.fromkeys(cited) if c not in retrieved]
    body = _CITE.sub("", text)
    allowed = numbers(allowed_text) | numbers(question)
    stated = [norm_number(n) for n in NUMBER.findall(body)]
    bad = [n for n in dict.fromkeys(stated) if n not in allowed]
    ok = [n for n in dict.fromkeys(stated) if n in allowed]
    clean = _CITE.sub(lambda m: "" if m.group(1) in dropped else f"[{m.group(1)}]", text)
    clean = re.sub(r"\s{2,}", " ", clean).strip()
    added = []
    if not valid and retrieved:
        added = retrieved[:1]
        clean = f"{clean} [{added[0]}]"
    return {"cited": valid, "dropped": dropped, "cites_added_by_code": added,
            "numbers_ok": ok, "numbers_bad": bad, "text": clean, "passed": not bad}
