"""Code decides, the model narrates. A model draft is kept only if every id it cites is
one it was given, it cites at least one, and every number in it appears in the facts.
Otherwise the deterministic text is shown and the label says why."""

from __future__ import annotations

import re

from replay import llm

_NUM = re.compile(r"(?<![\w.])\d+(?:\.\d+)?")
_ID = re.compile(r"\[([A-Z]\d+(?:\s*,\s*[A-Z]\d+)*)\]")
RCA_SYSTEM = ("You are an on-call assistant. In two short sentences state the most likely "
              "cause using only the facts given, citing the change id first and then log ids, "
              "each in its own square brackets, like [C2] and [L3].")
NOTE_SYSTEM = ("You write a short follow-up to a prospect's engineering team. In two short "
               "sentences say what the pilot will connect, then copy the Coverage gap item, using "
               "only the facts given. Cite each item id in its own square brackets, like [P2].")


def rca_facts(card_tick: dict) -> tuple[str, list[str], str]:
    top = card_tick["top"]
    lines = [f"Cause candidate change [{top['change']}]: {top['desc']}."]
    for e in top["evidence_items"]:
        lines.append(f"[{e['id']}] {e['text']} (minute {e['minute']} from the alert).")
    ids = [e["id"] for e in top["evidence_items"]]
    cites = " ".join(f"[{i}]" for i in ids)
    det = (f"Most likely cause: {top['desc']} ({top['kind']} change {top['change']}), "
           f"followed by new errors. Evidence: {cites}.")
    return "\n".join(lines), ids, det


def note_facts(p: dict) -> tuple[str, list[str], str]:
    shown = [i for i in p["checklist"] if i["group"] in ("Access", "Scope")]
    lines = [f"[{i['id']}] {i['text']}" for i in shown]
    ids = [i["id"] for i in shown]
    gaps = [i for i in shown if i["group"] == "Scope"]
    det = ("Pilot scope: " + ", ".join(c["name"] for c in p["connectors"]) + ". "
           + (f"Main gap: {gaps[0]['text']} [{gaps[0]['id']}]" if gaps
              else "Every replayed incident class is covered."))
    return "\n".join(lines), ids, det


def check(text: str, facts: str, ids: list[str], must: tuple[str, ...] = ()) -> str | None:
    cited = [i.strip() for grp in _ID.findall(text) for i in grp.split(",")]
    if not cited:
        return "it cited no evidence id"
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
