import json
import math
from functools import lru_cache

from . import access, contract
from .chunking import STRATEGIES
from .index import DATA, MODES, index
from .redact import count_pii


def questions() -> list[dict]:
    return json.loads((DATA / "questions.json").read_text())


def quality(strategy: str, mode: str, k: int) -> dict:
    ix = index("before_delivery", strategy)
    recalls, ranks, missed = [], [], []
    for item in questions():
        found = [p["doc_id"] for p in ix.search(item["q"], "review_attorney", mode, k)["passages"]]
        relevant = set(item["relevant"])
        recalls.append(len(relevant & set(found)) / len(relevant))
        ranks.append(next((1 / n for n, d in enumerate(found, 1) if d in relevant), 0.0))
        if not relevant <= set(found):
            missed.append(item["q"])
    n = len(recalls)
    return {
        "chunking": strategy,
        "mode": mode,
        "recall": round(math.fsum(recalls) / n, 3),
        "mrr": round(math.fsum(ranks) / n, 3),
        "missed": missed,
    }


@lru_cache(maxsize=1)
def report() -> dict:
    gate = contract.load("retrieval")
    serving, limits = gate["serving"], gate["gates"]
    k = serving["k"]
    table = [quality(s, m, k) for s in STRATEGIES for m in MODES]
    live = next(r for r in table if r["chunking"] == serving["chunking"] and r["mode"] == serving["mode"])
    leaks = superseded = checked = 0
    for snapshot in ("before_delivery", "after_delivery"):
        ix = index(snapshot, serving["chunking"])
        for item in questions():
            for role in access.ROLES:
                for mode in MODES:
                    for p in ix.search(item["q"], role, mode, k)["passages"]:
                        checked += 1
                        leaks += not access.may_see(role, p)
                        superseded += p["superseded_by"] is not None
    pii = sum(count_pii(t) for t in index("before_delivery", serving["chunking"]).chunk_texts())
    checks = [
        ("Recall at 5", live["recall"], ">=", limits["min_recall_at_k"]),
        ("Mean reciprocal rank", live["mrr"], ">=", limits["min_mrr"]),
        ("Passages a role may not read", leaks, "<=", limits["max_access_leaks"]),
        ("Personal identifiers in the index", pii, "<=", limits["max_pii_in_index"]),
        ("Superseded passages returned", superseded, "<=", limits["max_superseded_results"]),
    ]
    gates = [
        {"check": c, "value": v, "rule": f"{op} {t}", "passed": v >= t if op == ">=" else v <= t}
        for c, v, op, t in checks
    ]
    return {
        "serving": serving,
        "questions": len(questions()),
        "passages_checked": checked,
        "table": table,
        "gates": gates,
        "passed": all(g["passed"] for g in gates),
    }
