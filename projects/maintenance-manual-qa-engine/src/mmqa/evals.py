import json
import sys

from . import agent
from .golden import GOLDEN
from .search import retrieve

CONFIGS = [
    ("naive", "bm25"),
    ("naive", "hybrid"),
    ("layout", "bm25"),
    ("layout", "hybrid_rerank"),
]
GATE = {"hit3": 0.9, "mrr": 0.8, "answer": 0.85, "refusal_recall": 1.0, "false_refusal": 0.0}


def _present(facts: list[str], text: str) -> bool:
    low = " ".join(text.lower().split())
    return all(" ".join(f.lower().split()) in low for f in facts)


def run_config(mode: str, strategy: str) -> dict:
    index = agent.index_for(mode)
    answerable = [g for g in GOLDEN if not g.get("refuse")]
    unanswerable = [g for g in GOLDEN if g.get("refuse")]
    h1 = h3 = rr = ans = 0.0
    misses = []
    for g in answerable:
        hits = retrieve(index, g["q"], strategy, 5)
        pos = next((i for i in range(len(hits)) if _present(g["facts"], " ".join(h["chunk"].text for h in hits[: i + 1]))), None)
        if pos is None:
            misses.append(g["q"])
        else:
            rr += 1 / (pos + 1)
            h1 += pos == 0
            h3 += pos < 3
        r = agent.ask(g["q"], mode, strategy)
        ans += (not r["refused"]) and _present(g["facts"], r["answer"])
    refused_bad = sum(1 for g in unanswerable if not agent.ask(g["q"], mode, strategy)["refused"])
    false_ref = sum(1 for g in answerable if agent.ask(g["q"], mode, strategy)["refused"])
    n = len(answerable)
    return {"chunker": mode, "strategy": strategy, "chunks": len(index.chunks), "hit1": round(h1 / n, 3), "hit3": round(h3 / n, 3), "mrr": round(rr / n, 3),
            "answer": round(ans / n, 3), "refusal_recall": round(1 - refused_bad / len(unanswerable), 3), "false_refusal": round(false_ref / n, 3),
            "misses": misses, "n_answerable": n, "n_unanswerable": len(unanswerable)}


def gate(row: dict) -> list[str]:
    fails = [f"{k} {row[k]} < {v}" for k, v in GATE.items() if k not in ("false_refusal",) and row[k] < v]
    if row["false_refusal"] > GATE["false_refusal"]:
        fails.append(f"false_refusal {row['false_refusal']} > {GATE['false_refusal']}")
    return fails


def run_all() -> dict:
    rows = [run_config(m, s) for m, s in CONFIGS]
    best = rows[-1]
    return {"rows": rows, "gate": GATE, "gate_failures": gate(best), "gate_config": f"{best['chunker']} + {best['strategy']}"}


if __name__ == "__main__":
    res = run_all()
    print(json.dumps(res, indent=1))
    sys.exit(1 if res["gate_failures"] else 0)
