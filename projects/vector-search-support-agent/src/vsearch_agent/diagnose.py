"""Reproduce a customer's query, run probes, name the cause from the measurements, build a
fix and verify it. Code decides every verdict here; the model never touches this module."""

from __future__ import annotations

import json
from copy import deepcopy

from vsearch_agent.customers import CLUSTERS, index_for, search
from vsearch_agent.engine import NORMALIZED_TOKENIZER, matches, run_query

RECALL_MIN = 0.8
SPREAD_MIN = 3.0
OVERLAP_MAX = 0.5

CAUSES = {
    "healthy": "No fault found",
    "post_filter_starvation": "Filter applied after the nearest-neighbour search",
    "metric_mismatch": "Distance metric does not match the embeddings",
    "fts_tokenizer": "Full-text tokenizer does not normalise words",
    "overfetch_payload": "Query fetches far more rows and attributes than it shows",
    "unclear": "Cause not separated by the probes",
}


def _want_k(cust: dict) -> int:
    return cust["expect"]["min_results"]


def truth(cust: dict, query: dict) -> list[str]:
    """The exact cosine ranking over the filtered set: what the customer means by 'right'."""
    idx = index_for(cust)
    return run_query(idx, {**query, "mode": "vector", "top_k": _want_k(cust)},
                     exact_metric=cust["expect"]["metric"])["ids"]


def measure(cust: dict, query: dict, cfg: dict | None = None) -> dict:
    cfg = cfg or cust["index"]
    r = search(cust, query, cfg)
    out = {"n": r["rows"], "warm_ms": r["warm_ms"], "cold_ms": r["cold_ms"],
           "bytes": r["bytes"], "clusters_probed": r["clusters_probed"],
           "ids": r["ids"][:_want_k(cust)]}
    idx = index_for(cust, cfg)
    out["filter_ok"] = all(matches(idx.by_id[i], query.get("filters", {})) for i in r["ids"])
    if query["mode"] == "fts":
        must = cust["expect"]["must_include"]
        out["missing"] = [m for m in must if m not in r["ids"]]
    else:
        want = set(truth(cust, query))
        out["recall"] = round(len(want & set(r["ids"][:_want_k(cust)])) / max(1, len(want)), 2)
    return out


def _overlap_exact_metric(cust: dict, query: dict) -> float:
    idx = index_for(cust)
    mine = run_query(idx, {**query, "top_k": _want_k(cust)}, exact_metric=cust["index"]["metric"])
    want = set(truth(cust, query))
    return round(len(want & set(mine["ids"])) / max(1, len(want)), 2)


def _probes(cust: dict) -> list[dict]:
    q, idx = cust["query"], index_for(cust)
    stats = idx.stats(q.get("filters", {}))
    rep = measure(cust, q)
    probes = [{"id": "e1", "name": "Reproduce the report", "what": "the customer's query, as sent",
               "result": rep}]
    if q["mode"] == "fts":
        cfg = {**cust["index"], "tokenizer": NORMALIZED_TOKENIZER}
        probes.append({"id": "e2", "name": "Same query, normalising tokenizer",
                       "what": "lowercase, split on punctuation, light stemming (offline index)",
                       "result": measure(cust, q, cfg)})
        return _finish(probes, stats)
    probes.append({"id": "e2", "name": "Same query, filter inside the search",
                   "what": "filter_mode=pre, same probes",
                   "result": measure(cust, {**q, "filter_mode": "pre"})})
    probes.append({"id": "e3", "name": "Exact scan with the configured metric",
                   "what": "overlap of its top results with the exact cosine ranking",
                   "result": {"overlap_with_cosine": _overlap_exact_metric(cust, q),
                              "norm_spread": stats["norm_spread"]}})
    lean = {**q, "top_k": min(q["top_k"], _want_k(cust)), "include_attributes": ["title"],
            "nprobe": min(q.get("nprobe", 4), 4)}
    probes.append({"id": "e4", "name": "Same query, lean (top_k = rows shown, title only)",
                   "what": "latency with the payload cut", "result": measure(cust, lean)})
    return _finish(probes, stats)


def _finish(probes: list[dict], stats: dict) -> list[dict]:
    probes.append({"id": f"e{len(probes) + 1}", "name": "Index statistics",
                   "what": "computed from the stored vectors and the filter", "result": stats})
    return probes


def _latency_bad(cust: dict, m: dict) -> bool:
    return m["warm_ms"] > cust["expect"]["warm_ms"] or m["cold_ms"] > cust["expect"]["cold_ms"]


def diagnose(cust: dict, probes: list[dict]) -> dict:
    by = {p["id"]: p["result"] for p in probes}
    rep, want = by["e1"], _want_k(cust)
    q = cust["query"]
    if q["mode"] == "fts":
        fixed = by["e2"]
        if rep["missing"] and not fixed["missing"]:
            return {"cause": "fts_tokenizer", "evidence": ["e1", "e2"], "headline": (
                f"The index tokenizer keeps case, punctuation and plurals, so "
                f"{', '.join(rep['missing'])} is never matched ({len(rep['missing'])} expected "
                f"article missing); with a normalising tokenizer it is returned.")}
        if not rep["missing"] and rep["n"] >= cust["expect"]["min_results"]:
            return {"cause": "healthy", "evidence": ["e1"],
                    "headline": "The expected articles are returned; nothing to fix."}
        return {"cause": "unclear", "evidence": ["e1", "e2"],
                "headline": "The expected article is missing with either tokenizer."}
    pre, metric_probe, lean = by["e2"], by["e3"], by["e4"]
    if rep["n"] < want and (pre["n"] > rep["n"] or pre["recall"] > rep["recall"] + 0.2):
        return {"cause": "post_filter_starvation", "evidence": ["e1", "e2"], "headline": (
            f"The filter runs after the nearest-neighbour search: only {rep['n']} of {want} "
            f"rows survive it. Filtering inside the search returns {pre['n']}.")}
    if (metric_probe["overlap_with_cosine"] < OVERLAP_MAX
            and metric_probe["norm_spread"] >= SPREAD_MIN):
        return {"cause": "metric_mismatch", "evidence": ["e3"], "headline": (
            f"The namespace ranks by Euclidean distance on vectors that are not unit length "
            f"(longest is {metric_probe['norm_spread']}x the shortest), so short documents win. "
            f"Only {int(metric_probe['overlap_with_cosine'] * want)} of {want} top results "
            f"agree with a cosine ranking.")}
    if _latency_bad(cust, rep) and not _latency_bad(cust, lean):
        return {"cause": "overfetch_payload", "evidence": ["e1", "e4"], "headline": (
            f"The query asks for {q['top_k']} rows with every attribute and probes "
            f"{rep['clusters_probed']} clusters: {rep['warm_ms']:.0f} ms warm, "
            f"{rep['cold_ms']:.0f} ms cold. Asking for what is shown takes {lean['warm_ms']:.0f} "
            f"ms warm and {lean['cold_ms']:.0f} ms cold.")}
    if (rep["n"] >= want and rep["recall"] >= RECALL_MIN and not _latency_bad(cust, rep)):
        return {"cause": "healthy", "evidence": ["e1"], "headline": (
            f"{rep['n']} rows returned, recall {rep['recall']:.2f} against the exact ranking, "
            f"{rep['warm_ms']:.0f} ms warm and {rep['cold_ms']:.0f} ms cold. Nothing to fix.")}
    return {"cause": "unclear", "evidence": ["e1"],
            "headline": "The probes did not separate a single cause; this needs a human."}


def fix_for(cust: dict, cause: str) -> dict:
    q, cfg = deepcopy(cust["query"]), deepcopy(cust["index"])
    changes: list[str] = []
    if cause == "post_filter_starvation":
        for nprobe in (q["nprobe"], q["nprobe"] * 2, CLUSTERS // 2, CLUSTERS):
            cand = {**q, "filter_mode": "pre", "nprobe": nprobe}
            if validate(cust, cand, cfg)["passed"]:
                break
        q = cand
        changes = ["Filter inside the search (filter_mode=pre), not on the candidates."]
        if q["nprobe"] != cust["query"]["nprobe"]:
            changes.append(f"nprobe {cust['query']['nprobe']} -> {q['nprobe']} so the filtered set is reached.")
    elif cause == "metric_mismatch":
        cfg = {**cfg, "metric": "cosine_distance", "normalized": True}
        changes = ["Create a new namespace with cosine_distance; a metric cannot be changed in place.",
                   "Normalise vectors on write and on query, then re-upsert the documents."]
    elif cause == "fts_tokenizer":
        cfg = {**cfg, "tokenizer": NORMALIZED_TOKENIZER}
        changes = ["Tokenizer: lowercase, split on punctuation, stem.",
                   "Re-index the text field (tokenizer changes apply to new writes only)."]
    elif cause == "overfetch_payload":
        q = {**q, "top_k": _want_k(cust), "include_attributes": ["title"],
             "nprobe": min(q["nprobe"], 4)}
        changes = [f"top_k {cust['query']['top_k']} -> {q['top_k']} (the rows the page shows).",
                   "Return only the title; fetch bodies by id when a result is opened.",
                   f"nprobe {cust['query']['nprobe']} -> {q['nprobe']}.",
                   "Send one cheap warm-up query after an idle period."]
    return {"query": q, "index": cfg, "changes": changes}


def validate(cust: dict, query: dict, cfg: dict | None = None) -> dict:
    cfg = cfg or cust["index"]
    m, ex = measure(cust, query, cfg), cust["expect"]
    checks = [{"id": "rows", "name": "returns enough rows", "ok": m["n"] >= ex["min_results"],
               "got": m["n"], "want": f">= {ex['min_results']}"},
              {"id": "filter", "name": "every row respects the filter", "ok": m["filter_ok"],
               "got": m["filter_ok"], "want": True}]
    if query["mode"] == "fts":
        checks.append({"id": "must", "name": "named articles are returned",
                       "ok": not m["missing"], "got": m["missing"] or "all present",
                       "want": ", ".join(ex["must_include"])})
    else:
        checks.append({"id": "recall", "name": "recall against the exact ranking",
                       "ok": m["recall"] >= RECALL_MIN, "got": m["recall"],
                       "want": f">= {RECALL_MIN}"})
    checks.append({"id": "warm", "name": "warm latency (modelled)", "ok": m["warm_ms"] <= ex["warm_ms"],
                   "got": m["warm_ms"], "want": f"<= {ex['warm_ms']} ms"})
    checks.append({"id": "cold", "name": "cold latency (modelled)", "ok": m["cold_ms"] <= ex["cold_ms"],
                   "got": m["cold_ms"], "want": f"<= {ex['cold_ms']} ms"})
    return {"checks": checks, "passed": all(c["ok"] for c in checks), "measured": m}


def docs_example(cust: dict, fix: dict, verdict: dict) -> str:
    body = json.dumps(fix["query"], indent=4)
    m = verdict["measured"]
    return (f'"""Verified against the synthetic index: {m["n"]} rows, '
            f'{m["warm_ms"]:.0f} ms warm, {m["cold_ms"]:.0f} ms cold (modelled)."""\n'
            f"import requests\n\nBASE = \"https://vector-search-support-agent.demo.tanglement.ai\"\n"
            f"query = {body}\n\n"
            f"r = requests.post(f\"{{BASE}}/api/customers/{cust['id']}/search\", json={{\"query\": query}})\n"
            f"rows = r.json()[\"rows\"]\nassert rows, \"no results\"\n"
            f"print([row[\"title\"] for row in rows[:5]])\n")


RISK_RULES = [
    ("query.filter_mode", lambda c, s: c["query"].get("filters") and c["query"].get("filter_mode") == "post"
     and s["filter_selectivity"] < 0.15,
     lambda c, s: f"The filter matches {s['filter_selectivity']:.0%} of documents and is applied after "
                  f"the search: any candidate set is mostly discarded."),
    ("stats.norm_spread", lambda c, s: not c["index"]["normalized"] and s["norm_spread"] >= SPREAD_MIN,
     lambda c, s: f"Stored vectors are not unit length (spread {s['norm_spread']}x): distance depends "
                  f"on document length."),
    ("env.namespace_idle_hours", lambda c, s: c["env"]["namespace_idle_hours"] >= 8,
     lambda c, s: f"The namespace sits idle {c['env']['namespace_idle_hours']} h at a time: the first "
                  f"query after idle is cold."),
    ("query.top_k", lambda c, s: c["query"]["top_k"] > c["expect"]["min_results"] * 5,
     lambda c, s: f"top_k is {c['query']['top_k']}, {c['query']['top_k'] // c['expect']['min_results']}x "
                  f"what the page shows."),
    ("index.tokenizer", lambda c, s: not c["index"]["tokenizer"]["stem"]
     or not c["index"]["tokenizer"]["lowercase"],
     lambda c, s: "The tokenizer does not lowercase or stem: queries match words literally."),
    ("index.metric", lambda c, s: c["query"]["mode"] == "vector" and c["index"]["metric"] != c["expect"]["metric"],
     lambda c, s: f"The namespace metric is {c['index']['metric']}; the customer expects "
                  f"{c['expect']['metric']}. Changing it means a new namespace and a re-upsert."),
]


def resolve(cust: dict, stats: dict, path: str):
    node = {**cust, "stats": stats}
    for part in path.split("."):
        node = node[part]
    return node


def risks(cust: dict, stats: dict) -> list[dict]:
    return [{"text": text(cust, stats), "source": path, "value": resolve(cust, stats, path)}
            for path, cond, text in RISK_RULES if cond(cust, stats)]


def plan(cause: str, ready: bool) -> list[dict]:
    steps = [{"step": "Reproduce the report on a synthetic index", "owner": "agent", "status": "done"},
             {"step": "Run probes and name the cause", "owner": "agent", "status": "done"}]
    if cause in ("healthy", "unclear"):
        last = ("Hand to a human with the probe results" if cause == "unclear"
                else "Send the docs example")
        return steps + [{"step": last, "owner": "support engineer", "status": "next"}]
    return steps + [
        {"step": "Verify the fix against the exact ranking", "owner": "agent",
         "status": "done" if ready else "failed"},
        {"step": "Apply the change in the customer's environment", "owner": "customer",
         "status": "next" if ready else "blocked"},
        {"step": "Re-run their real query set and confirm", "owner": "customer", "status": "pending"},
        {"step": "Publish the example in the docs", "owner": "support engineer",
         "status": "next" if ready else "blocked"}]


def analyze(cust: dict) -> dict:
    probes = _probes(cust)
    stats = probes[-1]["result"]
    d = diagnose(cust, probes)
    out = {"customer": cust["id"], "channel": cust["channel"], "message": cust["message"],
           "query": cust["query"], "index": cust["index"], "expect": cust["expect"],
           "probes": probes, "diagnosis": {**d, "label": CAUSES[d["cause"]]},
           "risks": risks(cust, stats)}
    fix = fix_for(cust, d["cause"])
    verdict = validate(cust, fix["query"], fix["index"])
    out["fix"] = {**fix, "validator": verdict, "ready": verdict["passed"],
                  "docs_example": docs_example(cust, fix, verdict) if verdict["passed"] else None}
    out["plan"] = plan(d["cause"], verdict["passed"])
    return out
