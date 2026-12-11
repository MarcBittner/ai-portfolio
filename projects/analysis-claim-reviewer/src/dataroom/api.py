import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import corpus, gateway, harness, llm, sqltool
from .artifacts import compose
from .evalrun import VARIANTS, run_eval

app = FastAPI(title="analysis-claim-reviewer")
STATIC = Path(__file__).parent / "static"
FILES = corpus.dataroom()
session = harness.Session(FILES)

GUIDED = [
    "Which segment has the most MRR in December 2025?",
    "What is net revenue retention for 2025?",
    "What is the CAC payback period?",
    "Which customers have a signed contract longer than three years?",
]
BAD_SQL = "DROP TABLE billing"


class AskIn(BaseModel):
    question: str = Field(max_length=300)
    use_model: bool = False


class SqlIn(BaseModel):
    query: str = Field(max_length=500)


class ComposeIn(BaseModel):
    expr: str = Field(max_length=120)


class DiligenceIn(BaseModel):
    narrate: bool = False


def visitor(req: Request) -> str:
    return (req.headers.get("x-forwarded-for") or (req.client.host if req.client else "")).split(",")[0].strip()


@app.get("/health")
def health():
    return {"ok": True, "gateway": gateway.configured()}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/room")
def room():
    reps = {}
    for n, r in session.room.reports.items():
        reps[n] = {"kind": r.kind, "role": r.role, "delimiter": {"\t": "tab"}.get(r.delimiter, r.delimiter),
                   "encoding": r.encoding, "rows_in": r.rows_in, "rows_ok": r.rows_ok,
                   "duplicates_collapsed": r.duplicates, "notes": r.notes,
                   "mapping": r.mapping,
                   "quarantined": [{"line": q.line, "raw": q.raw[:90], "reason": q.reason} for q in r.quarantined]}
    return {"files": [{"name": n, "bytes": len(b), "preview": b.decode("utf-8-sig", "replace")[:700]}
                      for n, b in FILES.items()],
            "reports": reps, "guided": GUIDED, "bad_sql": BAD_SQL, "tools": session.catalog(),
            "gateway": gateway.configured()}


@app.post("/api/diligence")
def diligence(body: DiligenceIn, req: Request):
    res = session.run_diligence()
    counts: dict[str, int] = {}
    for c in res["claims"]:
        counts[c["verdict"]] = counts.get(c["verdict"], 0) + 1
    res["counts"] = counts
    res["reconcile"] = next((s for s in res["trace"] if s["tool"] == "reconcile"), None)
    template = (f"Of {len(res['claims'])} management claims: {counts.get('confirmed', 0)} confirmed, "
                f"{counts.get('contradicted', 0)} contradicted, {counts.get('needs_review', 0)} need review, "
                f"{counts.get('no_data', 0)} cannot be checked from this room.")
    res["summary"] = {"text": template, "source": "template", "label": "written by code, no model"}
    if body.narrate:
        facts = res["compaction"]["ledger"]
        try:
            n = llm.narrate(facts, llm.allowed_numbers(facts + [template]), visitor(req))
            res["summary"] = {"text": n["text"], "source": "model", "label": n["label"], "tier": n["tier"]}
        except gateway.GatewayError as e:
            res["summary"]["note"] = f"model summary not used: {e}"
    return res


@app.post("/api/ask")
def ask(body: AskIn, req: Request):
    routed_by, note, tier = "rules", None, None
    call = None
    if body.use_model:
        try:
            p = llm.plan(body.question, visitor(req))
            call, routed_by, tier = p["call"], "model", p["label"]
            if call.get("tool") not in session.tools and call.get("tool") != "none":
                raise gateway.GatewayError("the model named a tool that does not exist")
        except gateway.GatewayError as e:
            call, routed_by, note = None, "rules", f"model not used: {e}"
    if call is None:
        call = harness.rule_route(body.question)
    res = session.answer(body.question, call)
    if body.use_model and routed_by == "model" and res["abstained"] and call.get("tool") != "none":
        fallback = harness.rule_route(body.question)
        note = f"the model's call was rejected; rule router used instead ({res['trace'][-1]['summary']})"
        routed_by, call = "rules", fallback
        res = session.answer(body.question, call)
    return {**res, "call": call, "routed_by": routed_by, "model_label": tier, "note": note}


@app.post("/api/sql")
def sql(body: SqlIn):
    try:
        return sqltool.run(session.room, body.query)
    except sqltool.SqlRejected as e:
        raise HTTPException(422, f"rejected: {e}") from e


@app.post("/api/compose")
def compose_api(body: ComposeIn):
    try:
        return compose(body.expr, session.arts)
    except ValueError as e:
        raise HTTPException(422, f"rejected: {e}") from e


@app.get("/api/artifacts")
def artifacts():
    return {k: a.public() for k, a in session.arts.items()}


@app.get("/api/eval")
def evaluate(variant: str = "full"):
    if variant not in VARIANTS:
        raise HTTPException(404, "unknown variant")
    return run_eval(variant, baseline_path=os.environ.get("EVAL_BASELINE"))
