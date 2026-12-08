"""Reference agent: answers a customer question from the retrieved sources with citations.

The model writes; code decides whether its text is shown. An answer is accepted only if every citation points at a
retrieved source and every number in it appears in a cited source. Otherwise the extractive answer is shown, labelled.
"""
from __future__ import annotations

import re
from typing import Any

from . import llm
from .backends import search
from .data import PROSPECTS
from .metrics import extractive_answer
from .poc import clean_config

NUM = re.compile(r"\$?\d[\d,]*(?:\.\d+)?%?")
CITE = re.compile(r"\[(\d+)\]")


def _nums(text: str) -> set[str]:
    return {m.group(0).rstrip(".,").lstrip("$").rstrip("%").replace(",", "") for m in NUM.finditer(text)}


def check_answer(text: str, sources: list[dict[str, Any]]) -> tuple[bool, str]:
    cited = {int(x) for x in CITE.findall(text)}
    if not cited:
        return False, "no citation"
    bad = sorted(c for c in cited if not 1 <= c <= len(sources))
    if bad:
        return False, f"cites source {bad[0]}, which was not retrieved"
    allowed: set[str] = set()
    for c in cited:
        allowed |= _nums(sources[c - 1]["text"])
    stray = sorted(_nums(CITE.sub("", text)) - allowed)
    if stray:
        return False, f"number {stray[0]} is not in the cited sources"
    return True, ""


def ask(pid: str, qid: str, backend: str | None, visitor: str = "", use_llm: bool = False) -> dict[str, Any]:
    p = PROSPECTS[pid]
    q = next(x for x in p["questions"] if x["id"] == qid)
    cfg = clean_config(pid)
    if backend:
        cfg["backend"] = backend
    hits = search(cfg["backend"], q["text"], {**cfg, "num_results": 3})
    ext = extractive_answer(q["text"], hits)
    base = " ".join(f"{e['text']} [{e['n']}]" for e in ext)
    sources = [{"n": i, "id": h["id"], "title": h["title"], "url": h["url"], "published": h["published"],
                "text": h["text"]} for i, h in enumerate(hits, 1)]
    out = {"question": q["text"], "backend": cfg["backend"], "sources": sources, "answer": base,
           "source": llm.source_label(None), "validated": True, "rejected": None}
    if not (use_llm and llm.enabled() and hits):
        return out
    system = ("You answer a question using only the numbered sources. Reply in at most two short sentences and put "
              "the source number in square brackets after each claim, like [1]. Do not use outside knowledge.")
    prompt = f"Question: {q['text']}\n\n" + "\n".join(f"[{s['n']}] {s['text']}" for s in sources)
    try:
        reply = llm.chat(system, prompt, visitor, max_tokens=110)
    except llm.LimitReached as e:
        out["source"] = e.label
        return out
    if reply is None:
        return out
    ok, why = check_answer(reply.text, sources)
    if ok:
        return {**out, "answer": reply.text, "source": llm.source_label(reply)}
    return {**out, "source": llm.source_label(reply, used_fallback=True), "rejected": {"text": reply.text, "why": why}}


def facts_for_case(bench: dict[str, Any]) -> dict[str, Any]:
    rows = {r["backend"]: r for r in bench["rows"]}
    w = rows[bench["winner"]]
    return {"winner": w["label"], "ndcg": w["ndcg"], "recall": f"{round(w['recall'] * 100)}",
            "p95": w["p95_ms"], "cost": f"{w['monthly_cost']:,}", "budget": f"{bench['requirements']['monthly_budget']:,}",
            "runner_up": rows[bench["runner_up"]]["label"] if bench["runner_up"] else "",
            "runner_ndcg": rows[bench["runner_up"]]["ndcg"] if bench["runner_up"] else 0}


def case_text(bench: dict[str, Any]) -> str:
    f = facts_for_case(bench)
    return (f"Recommend {f['winner']}: ranking quality (nDCG@5) {f['ndcg']}, {f['recall']}% of the right sources in the "
            f"top 3, p95 latency {f['p95']} ms, ${f['cost']} a month against a ${f['budget']} budget. "
            f"The closest alternative, {f['runner_up']}, scores {f['runner_ndcg']} nDCG.")


def case(bench: dict[str, Any], visitor: str = "", use_llm: bool = False) -> dict[str, Any]:
    base = case_text(bench)
    out = {"text": base, "source": llm.source_label(None), "rejected": None}
    if not (use_llm and llm.enabled()):
        return out
    f = facts_for_case(bench)
    allowed = _nums(" ".join(str(v) for v in f.values())) | {str(i) for i in range(11)}
    system = "You write two plain sentences for a technical buyer. Use only the figures given. No new numbers."
    prompt = ("Explain why we recommend this search backend for their agent. Figures: "
              f"backend {f['winner']}; nDCG@5 {f['ndcg']}; top-3 recall {f['recall']}%; p95 {f['p95']} ms; "
              f"cost ${f['cost']} a month; budget ${f['budget']}; runner-up {f['runner_up']} nDCG {f['runner_ndcg']}.")
    try:
        reply = llm.chat(system, prompt, visitor, max_tokens=90)
    except llm.LimitReached as e:
        return {**out, "source": e.label}
    if reply is None:
        return out
    stray = sorted(_nums(reply.text) - allowed)
    if stray or f["winner"].split(" (")[0].lower().split()[0] not in reply.text.lower():
        why = f"number {stray[0]} is not in the benchmark" if stray else "does not name the recommended backend"
        return {**out, "source": llm.source_label(reply, used_fallback=True), "rejected": {"text": reply.text, "why": why}}
    return {"text": reply.text, "source": llm.source_label(reply), "rejected": None}
