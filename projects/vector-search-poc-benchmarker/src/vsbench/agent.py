"""Requirements, design choice and the POC plan. The model proposes; code checks every claim."""

from __future__ import annotations

import ast
import re

from vsbench import llm
from vsbench.bench import BASELINE, Built, Design, benchmark, run_design
from vsbench.chunking import canonical
from vsbench.corpus import Prospect
from vsbench.health import apply_fix, diagnose, profile, risks

HIT_MARGIN = 0.05
HIT_FLOOR = 0.8
MAX_TOKENS = 60
_SCALE = {"thousand": 1_000, "million": 1_000_000}


def parse_requirements(notes: str) -> dict:
    recall = re.search(r"recall of at least ([0-9.]+)", notes)
    p95 = re.search(r"p95[^0-9]*?([0-9]+) ms", notes)
    budget = re.search(r"under ([0-9,]+) dollars", notes)
    qpm = re.search(r"about ([0-9.]+) (thousand|million) queries", notes)
    field = re.search(r"([a-z]+) is the only filter", notes)
    return {
        "recall_min": float(recall.group(1)) if recall else 0.9,
        "p95_ms": float(p95.group(1)) if p95 else 50.0,
        "monthly_budget_usd": float(budget.group(1).replace(",", "")) if budget else None,
        "monthly_queries": (int(float(qpm.group(1)) * _SCALE[qpm.group(2)]) if qpm else None),
        "filter_field": field.group(1) if field else None,
    }


def _numbers(text: str) -> list[float]:
    return [float(x.replace(",", "")) for x in re.findall(r"(?<![A-Za-z0-9])[0-9][0-9,]*\.?[0-9]*", text)
            if x.replace(",", "").replace(".", "", 1).isdigit()]


def numbers_supported(text: str, allowed: list[float]) -> bool:
    for x in _numbers(text):
        if not any(abs(x - a) <= max(0.006, 0.01 * abs(a)) or abs(x - a * 100) <= 0.6
                   for a in allowed):
            return False
    return True


def extract_requirements(p: Prospect, use_model: bool, visitor: str) -> dict:
    """Rules always produce the values; the model's reading is kept only field by field where it
    agrees with them, and every disagreement is reported."""
    rules = parse_requirements(p.notes)
    if not (use_model and llm.enabled()):
        return {**rules, "source": "offline rules (regex over the call notes)", "rejected_fields": []}
    system = "Extract requirements from call notes. Reply with one JSON object only."
    prompt = (f"{p.notes}\n\nJSON keys: recall_min, p95_ms, monthly_budget_usd, "
              "monthly_queries, filter_field. Numbers only, no units.")
    try:
        reply = llm.chat(system, prompt, visitor, max_tokens=MAX_TOKENS)
    except llm.LimitReached:
        reply = None
    got = llm.parse_json(reply.text) if reply else None
    if not got:
        return {**rules, "source": llm.label(reply, rejected=reply is not None),
                "rejected_fields": []}
    bad = [k for k in rules if k != "filter_field" and not _close(got.get(k), rules[k])]
    if got.get("filter_field") != rules["filter_field"]:
        bad.append("filter_field")
    note = (f"; {len(rules) - len(bad)} of {len(rules)} fields confirmed by the notes, "
            f"rejected: {', '.join(bad)} (values taken from the notes instead)") if bad else \
        f"; all {len(rules)} fields confirmed by the notes"
    return {**rules, "source": llm.label(reply) + note, "rejected_fields": bad}


def _close(a, b) -> bool:
    try:
        return b is not None and abs(float(a) - float(b)) <= max(1e-6, 0.01 * abs(float(b)))
    except (TypeError, ValueError):
        return False


def feasible(rows: list[dict], req: dict) -> tuple[list[dict], float]:
    best_hit = max(r["hit5"] for r in rows)
    ok = [r for r in rows
          if r["ann_recall"] >= req["recall_min"] and r["p95_ms"] <= req["p95_ms"]
          and (req["monthly_budget_usd"] is None or r["monthly_usd"] <= req["monthly_budget_usd"])
          and r["hit5"] >= max(HIT_FLOOR, best_hit - HIT_MARGIN)]
    ok.sort(key=lambda r: (r["monthly_usd"], -r["hit5"], r["p95_ms"]))
    return ok, best_hit


def pick_design(cands: list[dict], use_model: bool, visitor: str, req: dict) -> dict:
    top = cands[:3]
    choice = top[0]
    source, why = "offline rules (cheapest design that meets every target)", None
    if use_model and llm.enabled() and len(top) > 1:
        lines = "\n".join(
            f"{r['id']}: recall {r['ann_recall']}, hit5 {r['hit5']}, monthly ${r['monthly_usd']:,.0f}"
            for r in top)
        system = "You advise on a vector search pilot. Reply with one JSON object only."
        prompt = (f"Candidates that all meet the targets:\n{lines}\n"
                  'Pick one id; reason under 12 words. {"pick": "<id>", "reason": "<reason>"}')
        try:
            reply = llm.chat(system, prompt, visitor, max_tokens=MAX_TOKENS)
        except llm.LimitReached:
            reply = None
        got = llm.parse_json(reply.text) if reply else None
        row = next((r for r in top if got and r["id"] == got.get("pick")), None)
        reason = str(got.get("reason", "")) if got else ""
        if row and reason and numbers_supported(reason, _allowed(row, req)):
            return {"design": row, "source": llm.label(reply), "reason": reason, "rejected": None}
        source = llm.label(reply, rejected=reply is not None)
        why = (f"model proposed {got.get('pick') if got else 'unparseable text'}; "
               "not usable, so the rule choice stands") if reply else None
    return {"design": choice, "source": source, "reason": None, "rejected": why}


def _allowed(row: dict, req: dict) -> list[float]:
    vals = [row[k] for k in ("ann_recall", "hit5", "monthly_usd", "scanned_pct", "chunk_words",
                             "p95_ms", "p50_ms", "vectors")]
    vals += [req[k] for k in ("recall_min", "p95_ms", "monthly_budget_usd", "monthly_queries")
             if req.get(k) is not None]
    return [float(v) for v in vals]


def poc_script(p: Prospect, d: dict, req: dict) -> str:
    size = d["chunk_words"]
    mode = d["filter"]
    quant = "int8 scalar quantisation" if d["index"] == "sq8" else (
        "cluster probe" if d["index"].startswith("ivf") else "exact scan")
    return f'''"""POC for {p.id}: {size}-word chunks, {quant}, {mode}-filter on '{p.filter_field}'."""
NAMESPACE = "{p.id}-poc"
CHUNK_WORDS, OVERLAP = {size}, {int(size * 0.25)}
METADATA = {{"{p.filter_field}": "<one of {', '.join(p.filter_values)}>", "doc": "<source id>"}}
TOP_K = 10

def ingest(client, docs, embed):
    for doc in docs:
        for n, text in enumerate(chunks(doc.text, CHUNK_WORDS, OVERLAP)):
            client.upsert(NAMESPACE, id=f"{{doc.id}}#{{n}}", vector=embed(text),
                          metadata={{"{p.filter_field}": doc.{p.filter_field}.strip().upper(), "doc": doc.id}})

def search(client, embed, query, {p.filter_field}=None):
    flt = {{"{p.filter_field}": {{"$eq": {p.filter_field}}}}} if {p.filter_field} else None
    return client.query(NAMESPACE, vector=embed(query), top_k=TOP_K, filter=flt)

def acceptance(results, exact):
    assert recall(results, exact) >= {req['recall_min']}
    assert p95_ms(results) <= {req['p95_ms']}
'''


def check_script(script: str) -> bool:
    try:
        ast.parse(script)
    except SyntaxError:
        return False
    return True


def validate(p: Prospect, d: dict, req: dict, best_hit: float, findings: list[dict]) -> list[dict]:
    """Replay the chosen design on the labelled queries and check every target."""
    built = Built(p, d["chunk_words"])
    row = run_design(p, built, Design(d["chunk_words"], d["index"], d["filter"]))
    chunk_meta = {c.meta for c in built.chunks}
    checks = [
        ("Ingestion is clean (no blocking defect)", not findings,
         ", ".join(f["code"] for f in findings) or "no blocker found"),
        (f"Replayed recall vs exact >= {req['recall_min']}", row["ann_recall"] >= req["recall_min"],
         f"{row['ann_recall']}"),
        (f"Replayed hit@5 >= {HIT_FLOOR} and within {HIT_MARGIN} of the best design ({best_hit})",
         row["hit5"] >= max(HIT_FLOOR, best_hit - HIT_MARGIN), f"{row['hit5']}"),
        (f"Replayed p95 <= {req['p95_ms']:g} ms", row["p95_ms"] <= req["p95_ms"],
         f"{row['p95_ms']} ms"),
        ("Monthly read+storage within budget",
         req["monthly_budget_usd"] is None or row["monthly_usd"] <= req["monthly_budget_usd"],
         f"${row['monthly_usd']:,.0f}"),
        (f"Every chunk carries a valid '{p.filter_field}' value", chunk_meta <= set(p.filter_values),
         f"{len(chunk_meta - set(p.filter_values))} stray values"),
    ]
    return [{"check": c, "pass": bool(ok), "detail": det} for c, ok, det in checks]


def analyze(p: Prospect, use_model: bool = False, visitor: str = "") -> dict:
    findings = diagnose(p)
    return {"prospect": p.id, "title": p.title, "profile": profile(p),
            "requirements": extract_requirements(p, use_model, visitor),
            "findings": findings, "risks": risks(p, findings)}


def recommend(p: Prospect, use_model: bool = False, visitor: str = "") -> dict:
    a = analyze(p, use_model, visitor)
    req = a["requirements"]
    bench = benchmark(p)
    cands, best_hit = feasible(bench["designs"], req)
    base = next(r for r in bench["designs"] if r["id"] == BASELINE)
    out = {"analysis": a, "benchmark": bench, "baseline": base, "best_hit5": best_hit,
           "feasible_ids": [r["id"] for r in cands]}
    if not cands:
        cheapest = min((r for r in bench["designs"] if r["ann_recall"] >= req["recall_min"]),
                       key=lambda r: r["monthly_usd"], default=None)
        out.update(status="NOT READY", plan=None, checks=[
            {"check": "Ingestion is clean (no blocking defect)", "pass": not a["findings"],
             "detail": ", ".join(f["code"] for f in a["findings"]) or "no blocker found"},
            {"check": "At least one design meets every target", "pass": False,
            "detail": (f"cheapest design at the recall target is {cheapest['id']} at "
                       f"${cheapest['monthly_usd']:,.0f}/month" if cheapest else "none reach recall")}])
        return out
    pick = pick_design(cands, use_model, visitor, req)
    d = pick["design"]
    checks = validate(p, d, req, best_hit, a["findings"])
    script = poc_script(p, d, req)
    checks.append({"check": "Generated POC script parses", "pass": check_script(script),
                   "detail": f"{len(script.splitlines())} lines"})
    ready = all(c["pass"] for c in checks)
    out.update(status="READY" if ready else "NOT READY", checks=checks, plan={
        "design": d, "reason": pick["reason"], "source": pick["source"],
        "rejected": pick["rejected"], "script": script,
        "vs_baseline": {
            "baseline": base["id"], "monthly_usd_saved": round(base["monthly_usd"] - d["monthly_usd"], 2),
            "hit5_delta": round(d["hit5"] - base["hit5"], 3),
            "recall_delta": round(d["ann_recall"] - base["ann_recall"], 3)}})
    return out


def fix_and_rerun(p: Prospect, code: str, use_model: bool = False, visitor: str = "") -> dict:
    before = recommend(p, use_model, visitor)
    fixed = apply_fix(p, code)
    after = recommend(fixed, use_model, visitor)

    def head(r):
        row = next(x for x in r["benchmark"]["designs"] if x["id"] == BASELINE)
        return {"status": r["status"], "baseline_hit5": row["hit5"], "baseline_vectors": row["vectors"],
                "pick": r["plan"]["design"]["id"] if r.get("plan") else None}
    return {"code": code, "before": head(before), "after": head(after), "result": after}


__all__ = ["analyze", "recommend", "fix_and_rerun", "canonical"]
