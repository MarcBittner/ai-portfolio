"""Customer security Q&A: retrieval over controls and findings, cited answers, abstain when evidence is absent."""

import math
import re

from supplychain import llm
from supplychain.controls import CONTROLS, NOT_ASSESSED

STOP = set("a an the is are was of to in on for and or do does we our how what who when which it be by "
           "with at as from that this any have has".split())
MIN_SCORE = 2.0
MIN_COVERAGE = 0.4
SYSTEM = ("You answer an enterprise customer's security question in two short sentences using only the facts given. "
          "Cite control ids in square brackets exactly as given. Do not add numbers that are not in the facts.")


def tokens(text: str) -> list[str]:
    out = []
    for t in re.findall(r"[a-z0-9]+", text.lower()):
        if t in STOP:
            continue
        out.append(t[:-1] if len(t) > 4 and t.endswith("s") else t)
    return out


def build_docs(result: dict) -> list[dict]:
    by_control: dict[str, list[dict]] = {}
    for f in result["findings"]:
        by_control.setdefault(f["control"], []).append(f)
    docs = []
    for cid, (stmt, q) in CONTROLS.items():
        fs = by_control.get(cid, [])
        if cid in NOT_ASSESSED:
            status = f"not assessed ({NOT_ASSESSED[cid]})"
        elif fs:
            status = "failing: " + "; ".join(f"{f['title']} [{f['id']}]" for f in fs)
        else:
            status = "passing, no gaps found in the collected evidence"
        text = f"{cid} {stmt} {q} {status} " + " ".join(f["why"] + " " + f["area"] for f in fs)
        docs.append({"id": cid, "kind": "control", "statement": stmt, "status": status,
                     "findings": [f["id"] for f in fs], "text": text,
                     "status_word": "failing" if fs else "not assessed" if cid in NOT_ASSESSED else "passing"})
    return docs


def retrieve(question: str, docs: list[dict], k: int = 2) -> list[tuple[float, dict]]:
    q = set(tokens(question))
    n = len(docs)
    toks = [set(tokens(d["text"])) for d in docs]
    df = {t: sum(t in s for s in toks) for t in q}
    scored = []
    for d, s in zip(docs, toks, strict=True):
        hit = [t for t in q if t in s and df[t]]
        score = sum(math.log(1 + n / df[t]) for t in hit)
        if score >= MIN_SCORE and len(hit) / len(q) >= MIN_COVERAGE:
            scored.append((score, d))
    scored.sort(key=lambda x: (-x[0], x[1]["id"]))
    return scored[:k]


def _deterministic(hits: list[dict]) -> str:
    return " ".join(f"{d['id']}: {d['statement']}. Status: {d['status']}." for d in hits)


def _valid(text: str, allowed: set[str], facts: str) -> bool:
    cited = set(re.findall(r"\[([A-Z0-9.\-]+)\]", text))
    nums = set(re.findall(r"\d+", text)) - set(re.findall(r"\d+", facts))
    return bool(cited) and cited <= allowed and not nums


def answer(question: str, result: dict, use_model: bool = False, visitor: str = "") -> dict:
    docs = build_docs(result)
    top = retrieve(question, docs)
    if not top:
        return {"question": question, "abstained": True, "answer": "No evidence collected from this estate "
                "answers that. Nothing was collected for it, so no answer is given.", "citations": [], "retrieved": [],
                "source": "abstain", "tier": "offline", "label": "no model used"}
    hits = [d for _, d in top]
    allowed = {d["id"] for d in hits} | {fid for d in hits for fid in d["findings"]}
    facts = _deterministic(hits)
    out = {"question": question, "abstained": False, "answer": facts,
           "citations": sorted(allowed), "retrieved": [d["id"] for d in hits],
           "source": "template", "tier": "offline", "label": "deterministic answer; no model used"}
    if use_model:
        top1 = hits[0]
        short = f"{top1['id']} status: {top1['status']}"[:300]
        ids = {top1["id"], *top1["findings"]}
        got = llm.chat(SYSTEM, f"Question: {question}\nFacts: {short}", visitor, max_tokens=50)
        if got and _valid(got["text"], ids, short):
            out["model_text"] = {"text": got["text"], "tier": got["tier"], "label": got["label"] or got["tier"],
                                 "model": got["model"], "ms": got["ms"]}
        elif got:
            out["model_note"] = "model phrasing discarded: it cited an unknown id or added a number"
        else:
            out["model_note"] = "model unavailable or on the offline tier; evidence answer only"
    return out
