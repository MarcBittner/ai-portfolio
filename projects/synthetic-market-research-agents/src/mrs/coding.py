"""Theme coding: keyword codebook in code, optional model help for answers the codebook cannot place."""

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


def parse_model_codes(text: str, allowed_ids: set[str]) -> dict[str, str]:
    """Accept only `ID: theme` lines whose id was asked about and whose theme is in the codebook."""
    out: dict[str, str] = {}
    for line in text.splitlines():
        if ":" not in line:
            continue
        rid, theme = (p.strip(" -*[]`").lower() for p in line.split(":", 1))
        rid = rid.upper()
        theme = theme.split()[0].strip(".,") if theme else ""
        if rid in allowed_ids and theme in THEMES:
            out[rid] = theme
    return out
