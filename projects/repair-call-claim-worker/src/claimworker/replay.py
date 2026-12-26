"""Runs the worker over calls that people have already decided."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date

from . import reader, rules, sample


def _one(call: dict) -> dict:
    heard = reader.read(call["turns"])
    today = date.today()
    d = rules.adjudicate(heard["reading"], sample.contract(heard["reading"]["contract"], today), [], today)
    human, paid = call["decided"]
    if d["outcome"] in ("ask", "refer"):
        verdict = "handed"
    elif d["outcome"] != human:
        verdict = "wrong"
    else:
        verdict = "same" if d["total"] == paid else "amount"
    notes = [f"{x['name']}: {n}" for x in d["lines"] for n in x["notes"]] if verdict == "amount" else []
    missing = f" Missing: {', '.join(d['missing'])}." if d["outcome"] == "ask" else ""
    return {"id": call["id"], "title": call["title"], "human": human, "human_total": paid, "worker": d["outcome"],
            "worker_total": d["total"], "verdict": verdict, "source": heard["source"],
            "difference": d["total"] - paid if verdict in ("same", "amount") else None,
            "said": [t["text"] for t in call["turns"] if t["who"] == "Shop"], "deductible": d["deductible"],
            "lines": [{k: x[k] for k in ("name", "hours_paid", "paid")} for x in d["lines"]] if d["total"] else [],
            "why": "; ".join(notes) or d["reason"] + missing}


def run() -> dict:
    with ThreadPoolExecutor(len(sample.PAST)) as pool:
        rows = list(pool.map(_one, sample.PAST))
    n = Counter(r["verdict"] for r in rows)
    return {"rows": rows, "summary": {k: n[k] for k in ("same", "amount", "handed", "wrong")}}
