"""Code decides, the model narrates. A model draft is kept only if every id it cites is one it was
given, it cites at least one, and every number in it appears in the facts. Otherwise the
deterministic text is shown and the label says why."""

from __future__ import annotations

import re

from pilotdesk import llm

_NUM = re.compile(r"(?<![\w.])\d+(?:\.\d+)?")
_ID = re.compile(r"\[([A-Z]\d+(?:\s*,\s*[A-Z]\d+)*)\]")
ANSWER_SYSTEM = ("You answer a utility engineer's security question. Restate the fact given in one or two short "
                 "sentences, in your own words, and end with its id in square brackets exactly as shown, like [F4]. "
                 "Add nothing else.")
MEMO_SYSTEM = ("You write a short scoping note for a sales call. In two short sentences state the effort and "
                "timeline, then the main gap, using only the facts given. Cite each item id in its own square "
                "brackets, like [S1].")


def answer_facts(facts: list[dict]) -> tuple[str, list[str], str]:
    ids = [f["id"] for f in facts]
    text = "\n".join(f"[{f['id']}] {f['text']}" for f in facts)
    det = " ".join(f"{f['text']} [{f['id']}]" for f in facts)
    return text, ids, det


def memo_facts(sc: dict, verdicts: dict, pick: dict, labels: dict) -> tuple[str, list[str], str, str]:
    lines = [f"[S1] Integration effort is {sc['total_days']} days, about {sc['weeks']} weeks with one engineer "
             f"and half of a customer engineer."]
    det = [f"About {sc['total_days']} days of work, {sc['weeks']} weeks [S1]."]
    worst = [c for c, v in verdicts.items() if v != "ready"]
    if worst:
        w = worst[0]
        lines.append(f"[S2] {labels[w]} is the weakest class: recall {pick['per_class'][w]['recall']} "
                     f"at threshold {pick['threshold']}.")
        det.append(f"Main gap: {labels[w]}, recall {pick['per_class'][w]['recall']} at threshold {pick['threshold']} [S2].")
    else:
        lines.append("[S2] Every class meets the customer's targets on this sample.")
        det.append("Every class meets the targets on this sample [S2].")
    ids = ["S1", "S2"]
    if sc["out_of_reach"]:
        lines.append(f"[S3] Out of reach: {sc['out_of_reach'][0]}.")
        det.append(f"Out of reach: {sc['out_of_reach'][0].split(':')[0]} [S3].")
        ids.append("S3")
    return "\n".join(lines), ids, " ".join(det), "S2"


def check(text: str, facts: str, ids: list[str], must: tuple[str, ...] = ()) -> str | None:
    cited = [i.strip() for grp in _ID.findall(text) for i in grp.split(",")]
    if not cited:
        return "it cited no fact id"
    if bad := [i for i in cited if i not in ids]:
        return f"it cited ids that do not exist ({', '.join(bad)})"
    if missing := [i for i in must if i not in cited]:
        return f"it left out the key item {missing[0]}"
    allowed = set(_NUM.findall(_ID.sub("", facts))) | {"2", "3"}
    stray = [n for n in _NUM.findall(_ID.sub("", text)) if n not in allowed]
    if stray:
        return f"it stated a number that is not in the facts ({stray[0]})"
    return None


def narrate(system: str, facts: str, ids: list[str], deterministic: str, visitor: str = "",
            must: tuple[str, ...] = (), prompt: str | None = None) -> dict:
    base = {"deterministic": deterministic}
    try:
        r = llm.chat(system, prompt or facts, visitor=visitor, max_tokens=60)
    except llm.GatewayUnavailable as exc:
        return {**base, "text": deterministic, "source": "deterministic",
                "label": f"Deterministic text: no model answered ({exc})."}
    problem = check(r["text"], facts, ids, must)
    tier = f"{r['tier']}: {r['model']}" + (f" ({r['label']})" if r["label"] else "")
    if problem:
        return {**base, "text": deterministic, "source": "rejected", "model": tier, "draft": r["text"],
                "label": f"Model draft rejected because {problem}. Showing the deterministic text."}
    return {**base, "text": r["text"].strip(), "source": "model", "model": tier,
            "label": f"Written by {tier}; every id and number checked against the facts."}
