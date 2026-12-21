import time

from .store import USD_PER_MILLION_UNITS, Filters, IndexUnavailable, Result, Store, tokenize

SMALL_FILTER_ROWS = 150
STRATEGIES = ("relational", "search", "hybrid")


def choose(store: Store, terms: list[str], f: Filters) -> tuple[str, str]:
    if not terms:
        return "relational", "no search words: a filter query is a plain indexed SQL read"
    if not f.active:
        return "hybrid", "no filters: ranking runs over the whole index, nothing to join"
    where, args = f.sql()
    with store.lock:
        n = store.db.execute("SELECT COUNT(*) FROM docs" + where, args).fetchone()[0]
    if n <= SMALL_FILTER_ROWS:
        return "hybrid", f"filters keep only {n} rows: rank just those, reading few postings"
    return "hybrid", f"filters keep {n} rows: filter first so every hit passes them, then rank"


def run(store: Store, strategy: str, terms: list[str], f: Filters, limit: int) -> tuple[Result, float]:
    fn = {"relational": store.relational, "search": store.search, "hybrid": store.hybrid}[strategy]
    t0 = time.perf_counter()
    res = fn(terms, f, limit)
    return res, (time.perf_counter() - t0) * 1000


def usd_per_million_queries(units: float) -> float:
    return round(units * USD_PER_MILLION_UNITS, 2)


def plan_and_run(store: Store, q: str, f: Filters, limit: int, strategy: str = "auto") -> dict:
    terms = tokenize(q)
    reason = "strategy chosen by the caller"
    chosen = strategy
    if strategy == "auto":
        chosen, reason = choose(store, terms, f)
    degraded = None
    try:
        res, ms = run(store, chosen, terms, f, limit)
    except IndexUnavailable as e:
        degraded = f"{e}: answered from the relational store instead (ordering falls back to citations)"
        chosen_failed, chosen = chosen, "relational"
        res, ms = run(store, "relational", terms, f, limit)
        reason = f"{chosen_failed} failed; " + reason
    return {
        "strategy": chosen, "reason": reason, "degraded": degraded, "terms": terms,
        "ms": round(ms, 2), "units": round(res.units, 1), "usd_per_million_queries": usd_per_million_queries(res.units),
        "detail": res.detail, "results": store.fetch(res.ids),
    }


def compare(store: Store, q: str, f: Filters, limit: int) -> dict:
    terms = tokenize(q)
    with store.lock:
        ref_res = store.hybrid(terms, f, limit) if store.search_up else None
    reference = ref_res.ids if ref_res else None
    rows = []
    for s in STRATEGIES:
        try:
            res, ms = run(store, s, terms, f, limit)
        except IndexUnavailable as e:
            rows.append({"strategy": s, "error": str(e)})
            continue
        recall = None
        if reference:
            recall = round(len(set(res.ids) & set(reference)) / len(reference), 2)
        rows.append({"strategy": s, "ms": round(ms, 2), "units": round(res.units, 1), "returned": len(res.ids),
                     "recall_vs_exact_ranking": recall, "usd_per_million_queries": usd_per_million_queries(res.units),
                     "detail": res.detail})
    auto, why = choose(store, terms, f)
    return {"terms": terms, "rows": rows, "auto_pick": auto, "auto_reason": why,
            "reference": "hybrid (filter before ranking) is the exact answer" if reference else "search index down: no reference"}
