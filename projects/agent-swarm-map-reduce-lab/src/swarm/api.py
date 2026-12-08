from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import data, evaluate, llm, orchestrator, policy

STATIC = Path(__file__).parent / "static"
SEED = 7
app = FastAPI(title="agent-swarm-map-reduce-lab", docs_url=None, redoc_url=None)


@lru_cache(maxsize=1)
def ledger() -> tuple[list[policy.Rec], dict[str, policy.Violation], dict[str, policy.Rec]]:
    recs = data.generate(SEED)
    return recs, policy.find_violations(recs), {r.id: r for r in recs}


@lru_cache(maxsize=8)
def run_cached(key: str) -> dict:
    recs, truth, _ = ledger()
    return orchestrator.run(orchestrator.STRATEGIES[key], recs, truth, SEED)


@lru_cache(maxsize=1)
def compare_cached() -> dict:
    return evaluate.compare()


def _visitor(request: Request) -> str:
    return request.headers.get("x-forwarded-for", request.client.host if request.client else "").split(",")[0].strip()


class RunIn(BaseModel):
    strategy: str = Field(max_length=30)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "records": len(ledger()[0])}


@app.get("/api/overview")
def overview() -> dict:
    recs, truth, _ = ledger()
    by_cls = {c: sum(1 for v in truth.values() if v.cls == c) for c in policy.CLASSES}
    return {"records": len(recs), "employees": len({r.emp for r in recs}), "violations": len(truth), "by_class": by_cls,
            "rules": policy.RULE_TEXT, "sample": [r.line() for r in recs[:6]],
            "strategies": [{"key": s.key, "title": s.title, "shard_by": s.shard_by, "tier": s.tier, "waves": s.waves,
                            "verifier": s.verifier, "early_stop": s.early_stop} for s in orchestrator.STRATEGIES.values()]}


@app.post("/api/run")
def run(body: RunIn) -> dict:
    if body.strategy not in orchestrator.STRATEGIES:
        raise HTTPException(422, "unknown strategy")
    res = dict(run_cached(body.strategy))
    _, truth, by_id = ledger()
    res["missed_sample"] = [{"id": i, "cls": truth[i].cls, "line": by_id[i].line()} for i in res["missed"][:6]]
    fps = [i for i in res["accepted"] if i not in truth]
    res["false_positive_sample"] = [{"id": i, "line": by_id[i].line()} for i in fps[:6]]
    for k in ("accepted", "missed", "guess", "votes"):
        res.pop(k)
    return res


@app.get("/api/compare")
def compare() -> dict:
    return compare_cached()


@app.post("/api/adjudicate")
def adjudicate(request: Request) -> dict:
    _, truth, by_id = ledger()
    votes = run_cached("routed")["votes"]
    ids = llm.pick_disputed(votes, truth)
    return llm.adjudicate(ids, by_id, truth, _visitor(request))


@app.post("/api/summary")
def summary(request: Request) -> dict:
    rows = sorted(compare_cached()["rows"], key=lambda r: r["f1"])
    best, worst = rows[-1], rows[0]
    facts = {"best": best["title"], "best_f1": best["f1"], "best_cost": best["usd"], "worst": worst["title"], "worst_f1": worst["f1"]}
    r = llm.narrate(facts, _visitor(request))
    return {"text": r.text, "tier": r.tier, "label": r.label, "model_written": r.ok}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
