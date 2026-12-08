"""Theme coding: keyword codebook in code, optional model help for answers the codebook cannot place."""

import re

from .data import CODEBOOK, THEMES


def code_answer(text: str) -> dict:
    t = text.lower()
    hits = {th: sum(k in t for k in kws) for th, kws in CODEBOOK.items()}
    best = max(hits.values())
    if best == 0:
        return {"theme": None, "confidence": 0.0, "evidence": []}
    top = [th for th, h in hits.items() if h == best]
    conf = round(min(0.95, 0.5 + 0.2 * best) / len(top), 2)
    return {
        "theme": top[0] if len(top) == 1 else None,
        "confidence": conf if len(top) == 1 else 0.3,
        "evidence": [k for k in CODEBOOK[top[0]] if k in t],
    }


_LINE = re.compile(r"\b(R\d{2,3})\b[\s:\-=>*`\]]+(?:theme[\s:\-=*`]+)?([a-z]+)", re.IGNORECASE)


def parse_model_codes(text: str, allowed_ids: set[str]) -> dict[str, str]:
    """Accept only ids that were asked about with a theme that is in the codebook; first mention wins."""
    out: dict[str, str] = {}
    for rid, theme in _LINE.findall(text):
        rid, theme = rid.upper(), theme.lower()
        if rid in allowed_ids and theme in THEMES and rid not in out:
            out[rid] = theme
    return out
