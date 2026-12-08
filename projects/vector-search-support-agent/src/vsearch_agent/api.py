"""FastAPI service: synthetic customers, reproduce-and-diagnose, fix verification, a query
console over each customer's index, the offline eval and the static page. State is in
memory and rebuilt on start."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from vsearch_agent import __version__, customers, diagnose, evaluate, llm, narrate

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="vector-search-support-agent", version=__version__)
_eval_cache: dict = {}
_analysis: dict[str, dict] = {}


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (request.client.host if request.client else "")


def _cust(cid: str) -> dict:
    if cid not in customers.KIND_BY_ID:
        raise HTTPException(404, "unknown customer")
    return customers.customer(customers.KIND_BY_ID[cid], 0)


def _analyze(cid: str) -> dict:
    if cid not in _analysis:
        _analysis[cid] = diagnose.analyze(_cust(cid))
    return _analysis[cid]


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "customers": len(customers.GUIDED),
            "gateway": llm.configured()}


@app.get("/api/customers")
def list_customers() -> list[dict]:
    out = []
    for cid in customers.GUIDED:
        c = _cust(cid)
        out.append({"id": cid, "channel": c["channel"], "title": c["title"],
                    "message": c["message"], "mode": c["query"]["mode"]})
    return out


@app.get("/api/customers/{cid}")
def get_customer(cid: str) -> dict:
    c = _cust(cid)
    return {"id": cid, "channel": c["channel"], "title": c["title"], "message": c["message"],
            "query": c["query"], "index": c["index"], "expect": c["expect"], "env": c["env"],
            "sample": [{"id": d["id"], "title": d["title"], "attrs": d["attrs"]}
                       for d in c["docs"][:6]]}


@app.post("/api/customers/{cid}/analyze")
def analyze(cid: str) -> dict:
    return _analyze(cid)


class ValidateReq(BaseModel):
    query: dict = {}
    index: dict = {}
    preset: str = ""


@app.post("/api/customers/{cid}/validate")
def validate(cid: str, req: ValidateReq) -> dict:
    c = _cust(cid)
    q, cfg = {**c["query"], **req.query}, {**c["index"], **req.index}
    if req.preset == "naive":
        q, cfg = {**c["query"], **c["naive"].get("query", {})}, {**c["index"], **c["naive"].get("index", {})}
    try:
        verdict = diagnose.validate(c, q, cfg)
    except (KeyError, ValueError, TypeError) as exc:
        raise HTTPException(422, f"bad query or index: {exc}") from exc
    return {"query": q, "index": cfg, **verdict, "ready": verdict["passed"]}


@app.post("/api/customers/{cid}/triage")
def triage(cid: str, request: Request) -> dict:
    return narrate.triage(_cust(cid)["message"], _visitor(request))


@app.post("/api/customers/{cid}/reply")
def reply(cid: str, request: Request) -> dict:
    return narrate.reply(_analyze(cid), _visitor(request))


class SearchReq(BaseModel):
    query: dict


@app.post("/api/customers/{cid}/search")
def search(cid: str, req: SearchReq) -> dict:
    c = _cust(cid)
    q = {**c["query"], **req.query}
    if q.get("mode") not in ("vector", "fts") or not isinstance(q.get("text"), str):
        raise HTTPException(422, "query needs mode (vector|fts) and text")
    q["text"] = q["text"][:200]
    q["top_k"] = max(1, min(int(q.get("top_k", 10)), 500))
    idx = customers.index_for(c)
    try:
        r = customers.search(c, q)
    except (KeyError, ValueError, TypeError) as exc:
        raise HTTPException(422, f"bad query: {exc}") from exc
    rows = [{"id": i, "title": idx.by_id[i]["title"], "attrs": idx.by_id[i]["attrs"]}
            for i in r["ids"][:50]]
    return {"rows": rows, "n": r["rows"], "warm_ms": r["warm_ms"], "cold_ms": r["cold_ms"],
            "clusters_probed": r["clusters_probed"], "query": q,
            "note": "Latencies come from a declared cost model, not a stopwatch."}


@app.get("/api/eval")
def get_eval() -> dict:
    if not _eval_cache:
        _eval_cache.update(evaluate.run())
    return _eval_cache


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
