"""The model's two jobs: answer from retrieved excerpts, and propose new eval items. Code validates both."""
from __future__ import annotations

import json
import re
from typing import Any

from . import llm
from .build import sections_of, validate_item
from .text import norm, question_kind, sentences, tokens
from .workflows import Index, _expand, _pick, judge, v3

ANSWER_SYS = ("Answer the question using only the excerpts. Reply with JSON only: "
              '{"answer": "<the exact figure or role>", "quote": "<the exact sentence you used>"}. '
              'If the excerpts do not contain the answer reply {"answer": null}.')
PROPOSE_SYS = ("From the policy section, write one factual question and its answer. Reply with JSON only: "
               '{"question": "...", "answer": "<exact words from the section>", "quote": "<the exact sentence>"}.')


def _json(text: str) -> dict | None:
    m = re.search(r"\{.*?\}", text, re.S)
    try:
        return json.loads(m.group(0)) if m else None
    except ValueError:
        return None


def _excerpts(c: dict, question: str, k: int = 3) -> list[dict]:
    kind = question_kind(question)
    units = [{"section": s["id"], "doc": s["doc"], "status": s["status"], "text": x}
             for s in sections_of(c["docs"]) if s["status"] == "current" for x in sentences(s["text"])]
    idx = Index(c["docs"], units)
    ranked = idx.rank(_expand(question, c.get("glossary", {})))
    pref = [u for _, u in ranked if _pick(kind, u["text"])] or [u for _, u in ranked]
    return pref[:k]


def answer_with_model(c: dict, item: dict, visitor: str = "") -> dict[str, Any]:
    ex = _excerpts(c, item["question"])
    prompt = "Excerpts:\n" + "\n".join(f"[{u['section']}] {u['text']}" for u in ex) + f"\n\nQuestion: {item['question']}"
    base = v3(c, item["question"])
    reply = llm.chat(ANSWER_SYS, prompt, visitor, max_tokens=90)
    out: dict[str, Any] = {"id": item["id"], "question": item["question"], "gold": item["answer"],
                           "rules_answer": base["answer"]}
    if reply is None:
        return {**out, "source": llm.source_label(None), "model_answer": None, "accepted": False,
                "answer": base["answer"], "section": base["section"], "status": base["status"], "pass": judge(item, base)[0]}
    parsed = _json(reply.text) or {}
    ans, quote = parsed.get("answer"), str(parsed.get("quote") or "")
    src = next((u for u in ex if quote and quote in u["text"]), None)
    ok = bool(ans) and src is not None and norm(str(ans)) in norm(quote)
    if ans is None and not item["answerable"]:
        ok, src = True, None
    if ok and ans is not None:
        res = {"answer": str(ans), "section": src["section"], "status": src["status"]}
    elif ok:
        res = {"answer": None, "section": None, "status": None}
    else:
        res = {"answer": base["answer"], "section": base["section"], "status": base["status"]}
    return {**out, "source": llm.source_label(reply, used_fallback=not ok), "model_answer": ans, "accepted": ok,
            "answer": res["answer"], "section": res["section"], "pass": judge(item, res)[0],
            "tier": reply.tier}


def propose(c: dict, section_id: str, existing: list[dict], visitor: str = "") -> dict[str, Any]:
    sec = next((s for s in sections_of(c["docs"]) if s["id"] == section_id), None)
    if sec is None:
        raise KeyError(section_id)
    reply = llm.chat(PROPOSE_SYS, f"Section: {sec['heading']}\n{sec['text']}", visitor, max_tokens=140)
    if reply is None:
        return {"accepted": None, "reasons": ["no model answered"], "source": llm.source_label(None)}
    p = _json(reply.text) or {}
    item = {"question": str(p.get("question") or ""), "answer": str(p.get("answer") or ""),
            "quote": str(p.get("quote") or ""), "sources": [section_id], "answerable": True, "origin": "model",
            "kind": question_kind(str(p.get("question") or "")) or "none"}
    reasons = validate_item(item, c["docs"]) if item["question"] and item["answer"] else ["model reply was not a question with an answer"]
    if not reasons and any(norm(item["answer"]) == norm(e["answer"]) and set(tokens(item["question"])) == set(tokens(e["question"]))
                           for e in existing):
        reasons.append("duplicate of an existing item")
    return {"accepted": None if reasons else item, "reasons": reasons, "source": llm.source_label(reply, used_fallback=bool(reasons)),
            "raw": reply.text[:300]}



