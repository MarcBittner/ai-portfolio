"""From discovery notes to a validated POC configuration, risks and an engineer handoff."""
from __future__ import annotations

import json
import re
from datetime import date, timedelta
from typing import Any

from .backends import search
from .data import AS_OF, BACKENDS, PROSPECTS, hosts

FLOOR_RESULTS = 1


def _find(notes: list[dict[str, Any]], pattern: str) -> tuple[re.Match[str] | None, str | None]:
    for n in notes:
        m = re.search(pattern, n["text"])
        if m:
            return m, n["id"]
    return None, None


def extract_requirements(prospect: dict[str, Any]) -> dict[str, Any]:
    notes = prospect["notes"]
    src: dict[str, str] = {}
    m, nid = _find(notes, r"([\d.,]+)\s*([MK]?)\s+queries a month")
    vol = 0
    if m:
        vol = round(float(m.group(1).replace(",", "")) * {"M": 1_000_000, "K": 1_000, "": 1}[m.group(2)])
        src["monthly_queries"] = nid or ""
    m, nid = _find(notes, r"\$([\d,]+) a month")
    budget = int(m.group(1).replace(",", "")) if m else 0
    src["monthly_budget"] = nid or ""
    m, nid = _find(notes, r"p95[^.]*?(\d+) ms")
    p95 = int(m.group(1)) if m else 1000
    src["p95_budget_ms"] = nid or ""
    m, nid = _find(notes, r"last (\d+) (days|months)")
    days = int(m.group(1)) * (30 if m.group(2) == "months" else 1) if m else 0
    src["fresh_days"] = nid or ""
    m, nid = _find(notes, r"at least (\d+)%")
    floor = int(m.group(1)) / 100 if m else 0.8
    src["recall_floor"] = nid or ""
    m, nid = _find(notes, r"Allowlist: ([^;]+);")
    allow = [d.strip() for d in m.group(1).split(",")] if m else []
    src["include_domains"] = nid or ""
    return {"monthly_queries": vol, "monthly_budget": budget, "p95_budget_ms": p95, "fresh_days": days,
            "recall_floor": floor, "include_domains": allow, "sources": {k: v for k, v in src.items() if v}}


def build_config(prospect: dict[str, Any], backend: str, req: dict[str, Any] | None = None) -> dict[str, Any]:
    req = req or extract_requirements(prospect)
    start = (date.fromisoformat(AS_OF) - timedelta(days=req["fresh_days"])).isoformat() if req["fresh_days"] else None
    return {"backend": backend, "num_results": 5, "include_domains": list(req["include_domains"]),
            "start_published_date": start, "contents": "full_text"}


def validate(prospect: dict[str, Any], config: dict[str, Any]) -> dict[str, Any]:
    from .metrics import K, mean, recall
    req = extract_requirements(prospect)
    backend = config["backend"]
    if backend not in BACKENDS:
        return {"ready": False, "checks": [{"check": "backend", "ok": False, "detail": f"unknown backend {backend}"}],
                "failing": ["backend"], "per_query": []}
    per_q = []
    for q in prospect["questions"]:
        hits = search(backend, q["text"], config)
        ids = [h["id"] for h in hits]
        per_q.append({"qid": q["id"], "n": len(hits), "recall": recall(ids, q["gold"]),
                      "stale": [h["id"] for h in hits if req["fresh_days"] and h["published"] < _cutoff(req)]})
    rec = mean([x["recall"] for x in per_q])
    empty = [x["qid"] for x in per_q if x["n"] < FLOOR_RESULTS]
    stale = [x["qid"] for x in per_q if x["stale"]]
    cost = round(BACKENDS[backend]["cost_per_1k"] * req["monthly_queries"] / 1000)
    from .metrics import backend_row
    p95 = backend_row(backend, prospect["id"])["p95_ms"]
    checks = [
        {"check": "every question gets results", "ok": not empty,
         "detail": f"empty for {', '.join(empty)}" if empty else f"{len(per_q)}/{len(per_q)} questions answered",
         "sources": ["recorded questions"]},
        {"check": f"top-{K} recall at least {req['recall_floor']:.0%}", "ok": rec >= req["recall_floor"],
         "detail": f"measured {rec:.0%}", "sources": [req["sources"].get("recall_floor", "")]},
        {"check": "no source older than the window", "ok": not stale,
         "detail": f"stale sources for {', '.join(stale)}" if stale else "all sources inside the window",
         "sources": [req["sources"].get("fresh_days", "")]},
        {"check": f"p95 latency under {req['p95_budget_ms']} ms", "ok": p95 <= req["p95_budget_ms"],
         "detail": f"declared profile gives {p95} ms", "sources": [req["sources"].get("p95_budget_ms", "")]},
        {"check": f"monthly cost within ${req['monthly_budget']:,}", "ok": cost <= req["monthly_budget"],
         "detail": f"${cost:,} for {req['monthly_queries']:,} queries", "sources": [req["sources"].get("monthly_budget", "")]},
    ]
    return {"ready": all(c["ok"] for c in checks), "checks": checks,
            "failing": [c["check"] for c in checks if not c["ok"]], "per_query": per_q, "recall": round(rec, 3)}


def _cutoff(req: dict[str, Any]) -> str:
    return (date.fromisoformat(AS_OF) - timedelta(days=req["fresh_days"])).isoformat()


def _sentence_of(prospect: dict[str, Any], pattern: str) -> dict[str, str] | None:
    for n in prospect["notes"]:
        for s in re.split(r"(?<=[.;])\s+", n["text"]):
            if re.search(pattern, s):
                return {"id": n["id"], "quote": s.strip()}
    return None


def derive_risks(prospect: dict[str, Any], bench: dict[str, Any]) -> list[dict[str, Any]]:
    req = bench["requirements"]
    rows = {r["backend"]: r for r in bench["rows"]}
    win = rows[bench["winner"]]
    risks: list[dict[str, Any]] = []

    def add(text: str, sev: str, why: str, src: list[str], quote: str = "") -> None:
        risks.append({"text": text, "severity": sev, "why": why, "sources": src, "quote": quote})

    s = _sentence_of(prospect, r"SOC 2|data processing agreement|retention")
    if s:
        add("Security and legal paperwork gate the pilot start", "medium",
            "Customer named documents they need before any pilot; request them in week 1.", [s["id"]], s["quote"])
    s = _sentence_of(prospect, r"incumbent|Today we use|plain keyword search")
    if s:
        add("No trusted baseline to beat", "medium",
            "Run the incumbent through this same harness first so the win is measured, not asserted.", [s["id"]], s["quote"])
    s = _sentence_of(prospect, r"last \d+ (days|months)")
    if s:
        add("A hard date window shrinks result lists", "low",
            "Track the empty-result rate in the pilot; a window can leave a question with no sources.", [s["id"]], s["quote"])
    s = _sentence_of(prospect, r"Allowlist:")
    if s:
        add("Domain allowlist limits what the agent can ever find", "medium",
            "Answers hosted outside the listed domains are invisible; verify each domain exists and hosts the answers.",
            [s["id"]], s["quote"])
    best_q = max(bench["rows"], key=lambda r: 0.5 * r["ndcg"] + 0.5 * r["answer"])
    if best_q["backend"] != win["backend"]:
        why = "; ".join(best_q["blocked_by"]) or "ranked lower on the weighted score"
        add(f"Highest-quality backend ({best_q['label']}) is not the recommendation", "medium",
            f"Quality {0.5 * best_q['ndcg'] + 0.5 * best_q['answer']:.2f} vs "
            f"{0.5 * win['ndcg'] + 0.5 * win['answer']:.2f} for the pick: {why}.", ["benchmark"])
    if req["monthly_budget"] and win["monthly_cost"] > 0.7 * req["monthly_budget"]:
        add("Thin cost headroom", "medium",
            f"${win['monthly_cost']:,} of ${req['monthly_budget']:,} per month at the stated volume.",
            [req["sources"].get("monthly_budget", "")])
    worst = min(win["queries"], key=lambda x: (x["recall"], x["qid"]))
    if worst["recall"] < 1:
        q = next(q for q in prospect["questions"] if q["id"] == worst["qid"])
        add(f"Weakest question on the recommended backend: {worst['qid']}", "medium",
            f"Top-{bench['k']} recall {worst['recall']:.0%} for \"{q['text']}\"; tune or raise with the product team.",
            ["benchmark"])
    return risks


def handoff_markdown(prospect: dict[str, Any], bench: dict[str, Any], config: dict[str, Any],
                     validation: dict[str, Any], risks: list[dict[str, Any]]) -> str:
    req = bench["requirements"]
    lines = [f"# Handoff: {prospect['name']}", "",
             f"Recommended backend: **{BACKENDS[config['backend']]['label']}**.", "",
             "## Success criteria (from the discovery notes)",
             f"- top-3 recall at least {req['recall_floor']:.0%} on the customer's own questions "
             f"({', '.join(req['sources'].get('recall_floor', '').split())})",
             f"- p95 latency under {req['p95_budget_ms']} ms; monthly cost within ${req['monthly_budget']:,}",
             f"- sources newer than {req['fresh_days']} days" if req["fresh_days"] else "- no freshness limit stated",
             "", "## Configuration", "```json", json.dumps(config, indent=1), "```", "",
             "## Validated against the recorded questions"]
    lines += [f"- {'PASS' if c['ok'] else 'FAIL'}: {c['check']} ({c['detail']})" for c in validation["checks"]]
    lines += ["", "## Open risks"] + [f"- [{r['severity']}] {r['text']} ({', '.join(x for x in r['sources'] if x)})"
                                       for r in risks]
    lines += ["", "## Plan", "- Week 1: security and legal paperwork; baseline run of the incumbent through the harness.",
              "- Week 2: shadow traffic against the recommended backend; review misses with the customer.",
              "- Week 3: decision meeting on the numbers above; production hardening handed to the deployment engineer."]
    return "\n".join(lines)


def generate(pid: str, config: dict[str, Any] | None = None) -> dict[str, Any]:
    from .metrics import benchmark
    p = PROSPECTS[pid]
    bench = benchmark(pid)
    supplied = config is not None
    cfg = config or default_config(pid)
    val = validate(p, cfg)
    risks = derive_risks(p, bench)
    ready = val["ready"]
    return {"prospect": pid, "config": cfg, "config_source": "supplied by the customer" if supplied else "generated",
            "validation": val, "status": "ready" if ready else "blocked", "risks": risks,
            "handoff": handoff_markdown(p, bench, cfg, val, risks) if ready else None,
            "recommended_backend": bench["winner"]}


def default_config(pid: str) -> dict[str, Any]:
    from .metrics import benchmark
    p = PROSPECTS[pid]
    return build_config(p, benchmark(pid)["winner"])


def known_hosts() -> set[str]:
    return hosts()


def clean_config(pid: str) -> dict[str, Any]:
    p = PROSPECTS[pid]
    cfg = default_config(pid)
    if p.get("allowlist_truth"):
        cfg["include_domains"] = list(p["allowlist_truth"])
    return cfg
