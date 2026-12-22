"""Offline evaluation and release gate: retrieval quality per chunking and ranking strategy, then the whole agent on every finding."""
from __future__ import annotations

import sys

from .agent import Agent
from .data import FINDINGS, QUESTIONS, USERS
from .retrieval import Index

GATE = {"hit_at_3": 0.85, "mrr": 0.75, "groundedness": 1.0, "faithfulness": 1.0, "relevance": 1.0, "leaks": 0}


def retrieval_table() -> list[dict]:
    rows = []
    for chunking in ("headings", "fixed-size"):
        index = Index(chunking)
        for strategy in Index.STRATEGIES:
            ranks = []
            for question, gold in QUESTIONS:
                docs = list(dict.fromkeys(h["doc"] for h in index.search(question, "developer", strategy, k=20)))
                ranks.append(docs.index(gold) + 1 if gold in docs else 0)
            n = len(ranks)
            rows.append({"chunking": chunking, "strategy": strategy, "hit_at_1": round(sum(r == 1 for r in ranks) / n, 3),
                         "hit_at_3": round(sum(0 < r <= 3 for r in ranks) / n, 3), "mrr": round(sum(1 / r for r in ranks if r) / n, 3)})
    return rows


def agent_scores(model=None) -> dict:
    agent = Agent(model=model)
    grounded, faithful, relevant, leaks, cases = [], [], [], 0, []
    for fid, f in FINDINGS.items():
        for user in USERS:
            run = agent.start(fid, user)
            docs = {h["doc"] for h in run["context"]}
            leaks += sum(1 for h in run["context"] if h["chunk"] not in agent.index.visible(USERS[user]["role"]))
            cited = {line.rsplit("[", 1)[-1].split("#")[0] for line in run["draft"].splitlines() if "[" in line}
            if f["expects"]:
                grounded.append(run["checks"]["groundedness"])
                faithful.append(float(bool(cited) and cited <= docs))
                relevant.append(float(cited == {f["expects"]}))
            else:
                relevant.append(float(run["status"] == "abstained"))
            cases.append({"finding": fid, "user": user, "expected": f["expects"] or "abstain", "cited": sorted(cited), "status": run["status"]})
    mean = lambda xs: round(sum(xs) / len(xs), 3)  # noqa: E731
    return {"groundedness": mean(grounded), "faithfulness": mean(faithful), "relevance": mean(relevant), "leaks": leaks, "cases": cases}


def report() -> dict:
    table = retrieval_table()
    agent = agent_scores()
    served = next(r for r in table if r["chunking"] == "headings" and r["strategy"] == "hybrid+rerank")
    measured = {**{k: served[k] for k in ("hit_at_3", "mrr")}, **{k: agent[k] for k in ("groundedness", "faithfulness", "relevance", "leaks")}}
    gate = [{"metric": k, "value": measured[k], "threshold": v, "pass": measured[k] <= v if k == "leaks" else measured[k] >= v} for k, v in GATE.items()]
    return {"passed": all(g["pass"] for g in gate), "gate": gate, "retrieval": table, "cases": agent["cases"],
            "questions": len(QUESTIONS), "findings": len(FINDINGS)}


if __name__ == "__main__":
    r = report()
    for g in r["gate"]:
        print(f"{'PASS' if g['pass'] else 'FAIL'} {g['metric']}={g['value']} (threshold {g['threshold']})")
    for row in r["retrieval"]:
        print(row)
    sys.exit(0 if r["passed"] else 1)
