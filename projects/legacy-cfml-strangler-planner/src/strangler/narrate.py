"""Code decides, the model narrates. A model draft is kept only if every id it cites is
one it was given, it cites at least one, and every number in it appears in the facts.
Otherwise the deterministic text is shown and the label says why."""

from __future__ import annotations

import re

from strangler import llm

_NUM = re.compile(r"(?<![\w.])\d+(?:\.\d+)?")
_ID = re.compile(r"\[([A-Z]\d+(?:\s*,\s*[A-Z]\d+)*)\]")
NOTE_SYSTEM = ("You write a two-sentence readiness note for an on-call team before Open Enrollment. "
               "Use only the facts given. End every sentence with an item id in square brackets, like [W1].")


def note_facts(p: dict) -> tuple[str, list[str], str]:
    w = p["waves"]
    lines = [f"[{r['id']}] {r['title']}: cutover {r['cutover']}, legacy peak after {r['legacy_peak_after']} rps."
             for r in w[:3]]
    b = p["before"]
    pct = int(b["utilisation"] * 100)
    lines.append(f"Legacy tier peak is {b['peak_rps']} rps of {b['capacity_rps']:g} rps ({pct} percent).")
    ids = [r["id"] for r in w[:3]]
    det = (f"Peak load is {pct} percent of the legacy tier. "
           f"First cutover is {w[0]['title']} on {w[0]['cutover']} [{w[0]['id']}], "
           f"which takes the legacy peak down to {w[0]['legacy_peak_after']} rps.")
    return "\n".join(lines), ids, det


def check(text: str, facts: str, ids: list[str], must: tuple[str, ...] = ()) -> str | None:
    cited = [i.strip() for grp in _ID.findall(text) for i in grp.split(",")]
    if not cited:
        return "it cited no evidence id"
    if bad := [i for i in cited if i not in ids]:
        return f"it cited ids that do not exist ({', '.join(bad)})"
    if missing := [i for i in must if i not in cited]:
        return f"it left out the key item {missing[0]}"
    allowed = set(_NUM.findall(_ID.sub("", facts)))
    stray = [n for n in _NUM.findall(_ID.sub("", text)) if n not in allowed]
    if stray:
        return f"it stated a number that is not in the facts ({stray[0]})"
    return None


def narrate(system: str, facts: str, ids: list[str], deterministic: str, visitor: str = "",
            must: tuple[str, ...] = ()) -> dict:
    base = {"deterministic": deterministic}
    try:
        r = llm.chat(system, facts, visitor=visitor, max_tokens=60)
    except llm.GatewayUnavailable as exc:
        return {**base, "text": deterministic, "source": "deterministic",
                "label": f"Deterministic text: no model answered ({exc})."}
    problem = check(r["text"], facts, ids, must)
    tier = f"{r['tier']}: {r['model']}" + (f" ({r['label']})" if r["label"] else "")
    if problem:
        return {**base, "text": deterministic, "source": "rejected", "model": tier,
                "draft": r["text"],
                "label": f"Model draft rejected because {problem}. Showing the deterministic text."}
    return {**base, "text": r["text"].strip(), "source": "model", "model": tier,
            "label": f"Written by {tier}; every id and number checked against the evidence."}
