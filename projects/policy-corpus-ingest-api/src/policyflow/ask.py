"""Question answering over retrieved notices with checked citations."""

from __future__ import annotations

import re

from . import llm
from .search import search

SYSTEM = ("Answer the question in at most two short English sentences using only the numbered "
          "notices. Cite each claim like [1]. If they do not answer it, say so.")


def ask(question: str, visitor: str = "") -> dict:
    res = search(question, limit=3)
    hits = res["hits"]
    out = {"question": question, "expansions": res["expansions"], "sources": hits,
           "answer": "", "answer_by": "none", "model": None, "note": ""}
    if not hits:
        out["note"] = "Nothing in the corpus matches; ingest the sources first."
        return out
    context = "\n".join(f"[{i}] {h['title']} ({h['issuer']}, {h['published']}): "
                        f"{h['summary']}" for i, h in enumerate(hits, 1))
    try:
        r = llm.chat(SYSTEM, f"Notices:\n{context}\n\nQuestion: {question}", visitor=visitor,
                     max_tokens=90)
    except llm.GatewayUnavailable as exc:
        r = None
        out["note"] = f"No model answered ({exc})."
    if r:
        out["model"] = {"tier": r["tier"], "name": r["model"], "label": r["label"]}
        cited = {int(n) for n in re.findall(r"\[(\d+)\]", r["text"])}
        if cited and cited <= set(range(1, len(hits) + 1)):
            out["answer"], out["answer_by"] = r["text"].strip(), "model"
            return out
        out["note"] = (f"Model answer rejected: citations {sorted(cited) or 'missing'} do not "
                       f"match the {len(hits)} retrieved notices.")
    out["answer"] = f"{hits[0]['summary']} [1]"
    out["answer_by"] = "extractive"
    return out
