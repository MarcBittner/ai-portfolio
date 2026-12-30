"""Plan the questions, take a draft, verify it, try once more when it fails, and hand the rest to a person."""
import json
import re

from . import check, data, gateway

STOP = {"the", "a", "an", "is", "are", "does", "do", "by", "of", "what", "when", "how", "much", "in", "on", "to", "and", "or",
        "there", "any", "during"}


def retrieve(question: str, docs: dict, k: int = 3) -> list[dict]:
    words = {w for w in re.findall(r"[a-z]+", question.lower()) if w not in STOP}
    scored = []
    for key, d in docs.items():
        for page, text, _ in d["lines"]:
            n = sum(w[:5] in text.lower() for w in words)
            if n:
                scored.append((-n, key, page, text))
    return [{"doc": key, "page": page, "text": text} for _, key, page, text in sorted(scored)[:k]]


def review_one(item: dict, docs: dict) -> dict:
    steps = [f"Search the three documents: {len(retrieve(item['question'], docs))} lines found."]
    result, draft = None, None
    for n, draft in enumerate(item["drafts"][:2], 1):
        result = check.verify(draft, docs)
        steps.append(f"Draft {n}: {draft['claim']} \u2192 {result['verdict']}")
        if result["verdict"] != check.REJECTED:
            break
        if n < len(item["drafts"]):
            steps.append(f"Send the reason back and ask again: {result['reasons'][0]}")
    if result["verdict"] == check.REJECTED:
        steps.append("No draft passed. Nothing is shown to the customer as fact; a person gets it.")
    return {"id": item["id"], "question": item["question"], "claim": draft["claim"], "steps": steps, **result}


def review(docs: dict) -> dict:
    out = [review_one(i, docs) for i in data.FINDINGS]
    counts = {v: sum(r["verdict"] == v for r in out) for v in (check.SUPPORTED, check.REVIEW, check.REJECTED)}
    return {"findings": out, "counts": counts}


SYSTEM = ("You answer one question about project documents. Reply with JSON only: "
          '{"claim": str, "value": str, "doc": "lease|permit|drawing", "quote": str}. '
          "quote is copied word for word from one line. value is the number you state, as written in the quote.")


def ask_model(question: str, docs: dict, visitor: str = "") -> dict:
    text = "\n".join(f"[{key}] {line[1]}" for key, d in docs.items() for line in d["lines"])
    reply = gateway.chat(SYSTEM, f"{text}\n\nQuestion: {question}", visitor)
    m = re.search(r"\{.*\}", reply["text"], re.DOTALL)
    try:
        a = json.loads(m.group(0))
        draft = {"claim": str(a["claim"])[:300], "value": str(a["value"])[:60], "rule": "quoted",
                 "cites": [{"doc": str(a["doc"]), "quote": str(a["quote"])[:300]}]}
    except (AttributeError, ValueError, KeyError, TypeError) as e:
        raise RuntimeError("the model did not return the asked form") from e
    return {"claim": draft["claim"], "model": reply["model"] or reply["tier"], "ms": reply["ms"],
            **check.verify(draft, docs)}
