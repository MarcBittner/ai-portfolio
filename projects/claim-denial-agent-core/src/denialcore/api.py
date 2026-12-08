from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import __version__, llm
from .data import CLAIMS, CUSTOMERS, ONE_OFF_WORKFLOWS, TODAY
from .evaluate import run as run_eval
from .generalize import generalize, resolve
from .runner import advance, new_run
from .store import Store
from .tools import TOOLS

STATIC = Path(__file__).parent / "static"
MAX_RUNS = 200


class RunReq(BaseModel):
    session: str = Field(min_length=4, max_length=64)
    claim_id: str
    customer: str = ""
    view: str = "generalized"
    bad_model: bool = False


class Approve(BaseModel):
    note: str = Field(default="", max_length=300)


def visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (request.client.host if request.client else "")


def public(run: dict) -> dict:
    ctx = run["ctx"]
    return {"id": run["id"], "claim": run["claim"], "customer": run["customer"], "view": run["view"],
            "category": ctx["category"], "classification": run["classification"], "outcome": run["outcome"],
            "reason": run["reason"], "trace": run["trace"], "appeal": ctx.get("appeal"),
            "attachment": ctx.get("attachment"), "steps": [s["tool"] for s in run["steps"]]}


def create_app(store: Store | None = None) -> FastAPI:
    st = store or Store()
    app = FastAPI(title="claim-denial-agent-core", version=__version__)
    g = generalize(ONE_OFF_WORKFLOWS)

    def finish(run: dict, sid: str) -> dict:
        advance(run)
        st.log(sid, run["claim"], "run_" + run["outcome"], {"run": run["id"], "reason": run["reason"],
               "tools": [t["tool"] for t in run["trace"]]})
        if run["outcome"] == "awaiting_approval":
            run["review"] = st.add_review(sid, run["claim"], run["reason"],
                                          {"run": run["id"], "billed": run["ctx"]["claim"]["billed"]})
        return run

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok", "version": __version__, "gateway": bool(llm.gateway_url())}

    @app.get("/api/claims")
    def claims() -> dict:
        return {"today": TODAY.isoformat(), "customers": CUSTOMERS, "tools": {n: {"doc": t.doc, "params": {
                    k: {"default": p.default, "choices": list(p.choices), "min": p.lo, "max": p.hi}
                    for k, p in t.params.items()}} for n, t in TOOLS.items()},
                "claims": [{k: c[k] for k in ("id", "customer", "payer", "cpt", "dx", "billed", "carc", "remark", "story")}
                           for c in CLAIMS.values()]}

    @app.get("/api/generalize")
    def gen() -> dict:
        return {**g, "one_off": ONE_OFF_WORKFLOWS, "resolved": {c: resolve(g, c) for c in CUSTOMERS},
                "rule": "A tool is core when two or more customers use it; a tool one customer uses stays a customer extension."}

    @app.post("/api/run")
    def run(body: RunReq, request: Request) -> dict:
        claim = CLAIMS.get(body.claim_id)
        cust = body.customer or (claim or {}).get("customer", "")
        if not claim or cust not in CUSTOMERS or body.view not in ("generalized", "one_off"):
            raise HTTPException(404, "unknown claim, customer or view")
        steps = resolve(g, cust) if body.view == "generalized" else ONE_OFF_WORKFLOWS[cust]
        with st.lock:
            if len(st.runs) >= MAX_RUNS:
                st.runs.clear()
            rid = f"run-{len(st.audit) + 1}-{len(st.runs) + 1}"
            r = new_run(rid, claim, steps, st.submitted, visitor(request), body.bad_model)
            r.update(customer=cust, view=body.view, session=body.session)
            st.runs[rid] = r
            st.log(body.session, claim["id"], "run_started", {"run": rid, "customer": cust, "view": body.view})
            finish(r, body.session)
            return public(r) | {"review": r.get("review")}

    @app.get("/api/review")
    def review() -> list[dict]:
        return st.reviews[-50:]

    @app.post("/api/review/{review_id}/approve")
    def approve(review_id: int, body: Approve) -> dict:
        if len(body.note.strip()) < 3:
            raise HTTPException(422, "a reviewer note is required")
        with st.lock:
            item = st.approve(review_id, body.note.strip())
            if not item:
                raise HTTPException(404, "no pending review with that id")
            r = st.runs.get(item["proposed"]["run"])
            st.log(item["session"], item["claim"], "review_approved", {"review": review_id, "note": body.note.strip()})
            if not r:
                return {"review": item, "run": None}
            r["ctx"]["approved"] = body.note.strip()
            r["outcome"] = "running"
            finish(r, item["session"])
            return {"review": item, "run": public(r)}

    @app.get("/api/audit")
    def audit(session: str = "") -> dict:
        rows = [e for e in st.audit if not session or e["session"] == session][-100:]
        return {"chain": st.verify_chain(), "entries": rows}

    @app.get("/api/eval")
    def evaluation() -> dict:
        return _eval()

    @app.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(STATIC / "index.html")

    return app


@lru_cache(maxsize=1)
def _eval() -> dict:
    return run_eval()


app = create_app()
