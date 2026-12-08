from __future__ import annotations

from . import llm
from .data import DOMAINS, generate, vocab
from .stats import compare
from .variants import NaiveBayes, Rules

TRAIN, TEST = 120, 200
MIN_N, MAX_N = 10, 400


def run_offline(domain: str, seed: int = 1, reps: int = 2000, n: int = TEST) -> dict:
    train = generate(domain, TRAIN, seed)
    test = generate(domain, n, seed + 1000)
    a, b = Rules(domain), NaiveBayes(train)
    a_pred = [a.predict(r["text"]) for r in test]
    b_pred = [b.predict(r["text"]) for r in test]
    a_ok = [p == r["label"] for p, r in zip(a_pred, test, strict=True)]
    b_ok = [p == r["label"] for p, r in zip(b_pred, test, strict=True)]
    differ = [
        {"text": r["text"], "label": r["label"], "a": ap, "b": bp}
        for r, ap, bp in zip(test, a_pred, b_pred, strict=True) if ap != bp
    ][:6]
    return {
        "domain": domain, "title": DOMAINS[domain]["title"], "idea": DOMAINS[domain]["idea"],
        "seed": seed, "train": TRAIN, "labels": list(vocab(domain)),
        "a": a.name, "b": b.name, "result": compare(a_ok, b_ok, reps), "disagreements": differ,
    }


def run_llm(domain: str, seed: int = 1, visitor: str = "") -> dict:
    train = generate(domain, TRAIN, seed)
    test = generate(domain, TEST, seed + 1000)[: llm.CASES]
    labels = list(vocab(domain))
    a, b = Rules(domain), NaiveBayes(train)
    out = llm.classify(test, labels, visitor)
    if not out["available"]:
        return {"available": False, "note": out["note"]}
    c_ok = [p == r["label"] for p, r in zip(out["preds"], test, strict=True)]
    a_ok = [a.predict(r["text"]) == r["label"] for r in test]
    b_ok = [b.predict(r["text"]) == r["label"] for r in test]
    return {
        "available": True, "n": len(test), "tier": out["tier"], "label": out["label"], "note": out["note"],
        "acc": {"A": sum(a_ok) / len(test), "B": sum(b_ok) / len(test), "C": sum(c_ok) / len(test)},
        "c_vs_b": compare(b_ok, c_ok, 500),
        "answers": [{"text": r["text"], "label": r["label"], "c": p} for r, p in zip(test, out["preds"], strict=True)],
    }
