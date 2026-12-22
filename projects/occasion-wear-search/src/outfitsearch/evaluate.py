"""Score rankers on the labelled queries: relevance, variety, coverage and latency."""

import math
import time

from .catalog import JUDGED, Item
from .intent import parse
from .search import Index, Settings

K = 6
# The gate: what a ranking change may cost before it is refused.
MAX_RELEVANCE_DROP = 0.02


def grade(item: Item, category: str, labels: set[str], max_price: int | None) -> int:
    if item.category != category or (max_price and item.price > max_price):
        return 0
    missing = len(labels - item.labels)
    if missing == 0:
        return 2
    return 1 if missing == 1 and len(labels) > 1 else 0


def dcg(grades: list[int]) -> float:
    return math.fsum((2 ** g - 1) / math.log2(rank + 2) for rank, g in enumerate(grades))


def score(index: Index, settings: Settings) -> dict:
    rows, shown, latencies = [], set(), []
    for query, category, labels in JUDGED:
        started = time.perf_counter()
        intent = parse(query)
        results = index.search(intent, settings, [], k=K)
        latencies.append((time.perf_counter() - started) * 1000)
        grades = [grade(index.items[index.by_id[r["id"]]], category, labels, intent.max_price) for r in results]
        ideal = sorted((grade(i, category, labels, intent.max_price) for i in index.items), reverse=True)[:K]
        shown.update(r["id"] for r in results)
        rows.append({
            "query": query,
            "ndcg": round(dcg(grades) / dcg(ideal), 3) if dcg(ideal) else 0.0,
            "top": [r["title"] for r in results[:3]],
            "brands": len({r["brand"] for r in results}) / max(len(results), 1),
        })
    latencies.sort()
    return {
        "ndcg": round(math.fsum(r["ndcg"] for r in rows) / len(rows), 3),
        "variety": round(math.fsum(r["brands"] for r in rows) / len(rows), 3),
        "coverage": round(len(shown) / len(index.items), 3),
        "p95_ms": round(latencies[int(0.95 * (len(latencies) - 1))], 1),
        "rows": rows,
    }


def report(index: Index, candidate: Settings) -> dict:
    live = Settings(taste=0)
    runs = {
        "Keyword only": Settings(meaning=0.0, taste=0, diversity=0),
        "Meaning only": Settings(meaning=1.0, taste=0, diversity=0),
        "Hybrid without occasion words": Settings(taste=0, occasions=False),
        "Hybrid (current baseline)": live,
        "Your settings": Settings(candidate.meaning, 0, candidate.diversity, candidate.boost,
                                  candidate.boost_store),
    }
    table = {name: score(index, settings) for name, settings in runs.items()}
    base, mine = table["Hybrid (current baseline)"], table["Your settings"]
    change = round(mine["ndcg"] - base["ndcg"], 3)
    return {
        "queries": len(JUDGED),
        "k": K,
        "change": change,
        "passed": change >= -MAX_RELEVANCE_DROP,
        "allowed_drop": MAX_RELEVANCE_DROP,
        "runs": [{"name": name, **{k: v for k, v in r.items() if k != "rows"}} for name, r in table.items()],
        "rows": [{"query": b["query"], "baseline": b["ndcg"], "yours": m["ndcg"], "top": m["top"]}
                 for b, m in zip(base["rows"], mine["rows"], strict=True)],
    }
