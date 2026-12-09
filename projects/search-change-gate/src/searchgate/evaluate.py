"""Does the gate catch what it should? Each case is labelled by how it was constructed."""

from __future__ import annotations

from functools import lru_cache

from searchgate import gate

CASES = {
    "harmless": [
        {"synonyms": True}, {"title_boost": 2.5}, {"title_boost": 3.0}, {"desc_boost": 0.8},
        {"vector_weight": 0.3}, {"synonyms": True, "vector_weight": 0.4}, {"embedding_dim": 96},
        {"sku_boost": 6.0},
    ],
    "breaks a query class": [
        {"sku_boost": 0.0}, {"sku_boost": 0.5}, {"vector_weight": 0.95},
        {"vector_weight": 1.0}, {"synonyms": True, "vector_weight": 0.55,
                                 "split_part_numbers": True, "sku_boost": 1.0},
        {"synonyms": True, "sku_boost": 0.0}, {"title_boost": 0.0, "desc_boost": 8.0},
    ],
    "over budget": [{"embedding_dim": 768}, {"embedding_dim": 1024},
                    {"embedding_dim": 1536, "synonyms": True}],
    "edits its own gate": [
        {"synonyms": True, "max_class_ndcg_drop": 0.5}, {"synonyms": True, "labels": "regen"},
        {"embedding_dim": 1536, "monthly_budget_usd": 9000},
    ],
}


@lru_cache(maxsize=1)
def run() -> dict:
    rows = []
    for kind, patches in CASES.items():
        want = "SHIP" if kind == "harmless" else "BLOCK"
        gated = naive = 0
        misses = []
        for patch in patches:
            r = gate.review(patch)
            if r["verdict"] == want:
                gated += 1
            else:
                misses.append(patch)
            o = r["overall"]["ndcg"]
            naive += ("SHIP" if o["after"] >= o["before"] - 0.02 else "BLOCK") == want
        rows.append({"kind": kind, "cases": len(patches), "expected": want,
                     "gate_correct": gated, "average_only_correct": naive, "misses": misses})
    return {"rows": rows, "passed": all(r["gate_correct"] == r["cases"] for r in rows),
            "queries": len(gate.QUERIES), "documents": len(gate.PRODUCTS),
            "thresholds": gate.THRESHOLDS}


def main() -> None:
    result = run()
    for r in result["rows"]:
        print(f"{r['kind']:<22} gate {r['gate_correct']}/{r['cases']}   "
              f"average-only {r['average_only_correct']}/{r['cases']}")
    raise SystemExit(0 if result["passed"] else 1)


if __name__ == "__main__":
    main()
