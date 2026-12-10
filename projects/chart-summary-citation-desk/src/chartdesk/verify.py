"""Code check applied to every claim, whether rules or a model wrote it."""

import re

from chartdesk import charts
from chartdesk.summarize import ALLERGENS, DRUGS, FAMILY, NEGATED, PROBLEMS, TESTS, _has, _sentences, stopped_on

TERMS = DRUGS + PROBLEMS + TESTS + ALLERGENS
NUMBER = re.compile(r"\d+(?:\.\d+)?")
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")


def check(pid: str, claim: dict) -> list[str]:
    """Reasons to withhold a claim; an empty list means every part of it is backed by a cited line."""
    chart = charts.lines(pid)
    by_id = {ln["id"]: (i, ln) for i, ln in enumerate(chart)}
    if not claim["cites"]:
        return ["cites no chart line"]
    unknown = [c for c in claim["cites"] if c not in by_id]
    if unknown:
        return [f"cites {', '.join(unknown)}, which is not in this chart"]
    cited = [by_id[c] for c in claim["cites"]]
    source = " ".join(ln["text"] for _, ln in cited)
    dates = {ln["date"] for _, ln in cited}
    text, why = claim["text"], []
    why += [f"date {d} is not on the cited line" for d in DATE.findall(text) if d not in dates]
    bare = DATE.sub(" ", text)
    for t in TERMS:
        bare = re.sub(rf"\b{re.escape(t)}\b", " ", bare, flags=re.I)
    have = set(NUMBER.findall(source))
    why += [f"number {n} is not on the cited line" for n in NUMBER.findall(bare) if n not in have]
    named = [t for t in TERMS if _has(t, text)]
    why += [f"“{t}” is not on the cited line" for t in named if not _has(t, source)]
    for p in (t for t in named if t in PROBLEMS):
        mentions = [s for s in _sentences(source) if _has(p, s)]
        if mentions and not FAMILY.search(text) and all(FAMILY.search(s) for s in mentions):
            why.append(f"the cited line is about a relative, not this patient ({p})")
        elif mentions and not NEGATED.search(text) and all(NEGATED.search(s) for s in mentions):
            why.append(f"the cited line says the patient does not have {p}")
    if claim.get("section") == "medications":
        for d in (t for t in named if t in DRUGS):
            stop = stopped_on(d, chart, after=max(i for i, _ in cited) - 1)
            if stop:
                why.append(f"{d} was stopped on {stop['date']} ({stop['id']})")
    return why
