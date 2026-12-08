"""Code decides, model narrates: the model drafts the customer reply from the findings,
code checks it. A draft is kept only if it cites at least one existing evidence cell and
every number in it appears in the findings. Otherwise the deterministic reply is shown."""

from __future__ import annotations

import re

from tsdb_expert import llm

SYSTEM = ("You are a support engineer for a time-series database. Write a reply to the "
          "customer in 3 short sentences. Use only the facts and numbers given. Cite evidence "
          "cell ids in square brackets, like [c3].")
_NUM = re.compile(r"(?<![\w.])\d+(?:\.\d+)?")


def facts(inv: dict) -> str:
    c = inv["conclusion"]
    lines = [f"Ticket: {inv['ticket']['subject']}.", f"Diagnosis: {c['headline']}"]
    lines += [f"[{x['id']}] {x['finding']}" for x in inv["cells"] if x["id"] in c["evidence"]]
    if inv["proposal"]:
        lines.append(f"Proposed change: {inv['proposal']['text']}.")
    return "\n".join(lines)


def check(text: str, inv: dict) -> str | None:
    ids = {c["id"] for c in inv["cells"]}
    cited = re.findall(r"\[(c\d+)\]", text)
    if not cited:
        return "it cited no evidence cell"
    if bad := [i for i in cited if i not in ids]:
        return f"it cited cells that do not exist ({', '.join(bad)})"
    allowed = {n.replace(",", "") for n in _NUM.findall(facts(inv).replace(",", ""))}
    stray = [n for n in _NUM.findall(re.sub(r"\[c\d+\]", "", text).replace(",", ""))
             if n not in allowed]
    if stray:
        return f"it stated a number that is not in the findings ({stray[0]})"
    return None


def narrate(inv: dict, visitor: str = "") -> dict:
    base = {"deterministic": inv["conclusion"]["reply"]}
    if inv["conclusion"]["cause"] is None:
        return {**base, "text": base["deterministic"], "source": "deterministic",
                "label": "Deterministic reply: nothing was diagnosed."}
    try:
        r = llm.chat(SYSTEM, facts(inv), visitor=visitor, max_tokens=150)
    except llm.GatewayUnavailable as exc:
        return {**base, "text": base["deterministic"], "source": "deterministic",
                "label": f"Deterministic reply: no model answered ({exc}).", "detail": str(exc)}
    problem = check(r["text"], inv)
    tier = f"{r['tier']}: {r['model']}" + (f" ({r['label']})" if r["label"] else "")
    if problem:
        return {**base, "text": base["deterministic"], "source": "rejected",
                "label": f"Model draft rejected because {problem}. Showing the deterministic "
                         f"reply.", "model": tier, "draft": r["text"]}
    return {**base, "text": r["text"].strip(), "source": "model", "model": tier,
            "label": f"Written by {tier}; checked against the evidence cells."}
