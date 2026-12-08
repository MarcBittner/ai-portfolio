"""The assistant: code decides, the model only phrases, code verifies."""

from libassist import calc, guard, model, verify
from libassist.kb import doc_by_id
from libassist.retrieve import index
from libassist.text import content_tokens, sentences

MIN_COVERAGE = 0.34
LOW_CONFIDENCE = 0.6
BAD_MODEL_OUTPUT = "Books can be renewed 9 times for 30 days each, see [d99] and [d03]."


def _confidence(hits: list[dict]) -> float:
    top = hits[0]
    margin = (top["score"] - hits[1]["score"]) / top["score"] if len(hits) > 1 else 1.0
    return round(0.6 * top["coverage"] + 0.4 * margin, 2)


def extractive(question: str, doc_id: str, computed: str) -> str:
    doc = doc_by_id(doc_id)
    q = set(content_tokens(question))
    sents = sentences(doc.text)
    ranked = sorted(range(len(sents)),
                    key=lambda i: (-len(q & set(content_tokens(sents[i]))), i))
    pick = sorted(ranked[:2]) if len(sents) > 2 else range(len(sents))
    body = " ".join(sents[i] for i in pick)
    return f"{computed + ' ' if computed else ''}{body} [{doc_id}]"


def decide(question: str) -> dict:
    """Deterministic disposition with no model call."""
    hit = guard.check(question)
    if hit and hit[0] == "refuse":
        return {"disposition": "refuse", "reason": hit[1], "hits": [], "confidence": 1.0}
    hits = index().search(question, k=3)
    if hit:
        return {"disposition": "escalate", "reason": hit[1], "hits": hits,
                "confidence": 1.0}
    if not hits or hits[0]["coverage"] < MIN_COVERAGE:
        return {"disposition": "escalate", "reason": "no_kb_answer", "hits": hits,
                "confidence": round(hits[0]["coverage"], 2) if hits else 0.0}
    return {"disposition": "answer", "reason": "kb_match", "hits": hits,
            "confidence": _confidence(hits)}


def ask(question: str, use_model: bool = False, simulate_bad: bool = False,
        visitor: str = "") -> dict:
    d = decide(question)
    out = {"question": question, **d, "model_called": False, "tier": "none",
           "answer": "", "answer_source": "none", "verification": None,
           "overridden": False, "computed": None, "flag_low_confidence": False}
    if d["disposition"] == "refuse":
        out["answer"] = guard.MESSAGES[d["reason"]]
        return out
    if d["disposition"] == "escalate":
        out["answer"] = ("I cannot answer that from the library's documents. I can "
                         "prepare a note for staff, who will follow up.")
        out["proposal"] = {"action": "open_staff_ticket", "status": "proposed",
                           "payload": {"question": question, "reason": d["reason"]}}
        return out

    top = d["hits"][0]["id"]
    fine = calc.detect_fine(question)
    computed = calc.describe(fine) if fine else ""
    out["computed"] = fine
    out["flag_low_confidence"] = d["confidence"] < LOW_CONFIDENCE
    ids = [h["id"] for h in d["hits"]]
    allowed = " ".join(doc_by_id(i).text for i in ids) + " " + computed
    fallback = extractive(question, top, computed)
    out["answer"], out["answer_source"] = fallback, "extractive"

    text = None
    if simulate_bad:
        text, out["tier"], out["model_called"] = BAD_MODEL_OUTPUT, "simulated", False
        out["model_text"] = text
    elif use_model:
        passages = [(i, doc_by_id(i).text) for i in ids[:2]]
        res = model.narrate(model.build_prompt(question, passages, computed), visitor)
        out["model_called"] = True
        if res and "text" in res:
            text = res["text"]
            out["tier"] = res["tier"]
            out["model"] = res["model"]
            out["tier_label"] = res["label"]
            out["model_text"] = text
        else:
            out["tier"] = "error"
            out["model_error"] = (res or {}).get("error", "no gateway configured")
    if text is not None:
        v = verify.check(text, ids, allowed, question)
        out["verification"] = v
        if v["passed"] and out["tier"] != "offline":
            out["answer"], out["answer_source"] = v["text"], "model"
        else:
            out["overridden"] = True
    return out
