"""The week-one note to the general manager. The model words it; code checks it against the plan."""
from __future__ import annotations

import re

from . import llm

SYSTEM = ("You are the new lead engineer writing to the general manager, who is not technical. "
          "Write at most four short plain sentences: what is risky today, what you fix first, what customers get this week. "
          "Use only the facts given. Do not add numbers, dates or promises.")


def facts(company: dict, weeks: list[dict]) -> dict:
    first = weeks[0]
    return {"product": company["name"],
            "risks": [s["why"] for s in first["fix"]] or ["No urgent gap was found."],
            "first_fixes": [s["title"] for s in first["fix"]] or ["Keep shipping"],
            "ships": first["ship"]}


def prompt(f: dict) -> str:
    return (f"Product: {f['product']}. Risk today: {' '.join(f['risks'])} First fix: {'; '.join(f['first_fixes'])}. "
            f"Customers get this week: {f['ships']}.")


def template(f: dict) -> str:
    return (f"{' '.join(f['risks'])} This week: {'; '.join(x[0].lower() + x[1:] for x in f['first_fixes'])}. "
            f"Customers also get this: {f['ships']}.")


def problems(text: str, f: dict) -> list[str]:
    allowed = set(re.findall(r"\d+", prompt(f)))
    bad = [f"number {n}" for n in re.findall(r"\d+", text) if n not in allowed]
    bad += [f"promise '{w}'" for w in ("guarantee", "rewrite", "100%", "no risk", "zero downtime") if w in text.lower()]
    words = {w for w in re.findall(r"[a-z]{5,}", f["ships"].lower())}
    if words and not words & set(re.findall(r"[a-z]{5,}", text.lower())):
        bad.append("leaves out what customers get")
    return bad


def write(company: dict, weeks: list[dict], visitor: str = "") -> dict:
    f = facts(company, weeks)
    reply, limit = None, None
    try:
        reply = llm.chat(SYSTEM, prompt(f), visitor=visitor, max_tokens=160)
    except llm.LimitReached as e:
        limit = e.limit
    if reply is not None:
        bad = problems(reply.text, f)
        if not bad:
            return {"text": reply.text, "source": llm.source_label(reply), "rejected": []}
        return {"text": template(f), "source": llm.source_label(reply, used_fallback=True), "rejected": bad}
    why = ("the shared model is busy" if limit == "busy" else "visitor limit reached" if limit else "no model answered")
    return {"text": template(f), "source": f"built-in template ({why})", "rejected": []}
