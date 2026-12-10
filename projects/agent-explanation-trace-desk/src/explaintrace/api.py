from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse

from .data import CASES, TENANTS
from .llm import bad_replies, rewrite
from .runtime import CANDIDATES, Run, run_case
from .trust import CHECKS, TIERS, audit_log, check, correlate, explain, redact, release_gate, verify_log

app = FastAPI(title="agent-explanation-trace-desk")
INDEX = Path(__file__).parent / "static" / "index.html"


def _run(case_id: str, candidate: str) -> Run:
    if case_id not in CASES or candidate not in CANDIDATES:
        raise HTTPException(404, "unknown case or release candidate")
    return run_case(case_id, candidate)


@app.get("/")
def index() -> FileResponse:
    return FileResponse(INDEX)


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/api/meta")
def meta() -> dict:
    return {
        "cases": [{"id": c["id"], "title": c["title"], "tenant": TENANTS[c["tenant"]], "product": c["product"]} for c in CASES.values()],
        "candidates": {k: {"label": v["label"], "change": v["change"]} for k, v in CANDIDATES.items()},
        "tiers": TIERS,
    }


@app.get("/api/run/{case_id}")
def get_run(case_id: str, candidate: str = "current") -> dict:
    run = _run(case_id, candidate)
    tree = correlate(run.spans)
    for s in tree["spans"]:
        # the browser never receives document text; the other lender's would be a leak of its own
        s["reads"] = [{k: r[k] for k in ("doc_id", "tenant", "via")} for r in s["reads"]]
        s["detail"] = redact(s["detail"])
    return {
        "case": {"id": case_id, "tenant": run.case["tenant"], "lender": TENANTS[run.case["tenant"]], "message": run.case["message"], "title": run.case["title"]},
        "trace": tree,
        "explain": explain(run),
        "checks": [{"name": CHECKS[k][0], "severity": CHECKS[k][2], "failures": v} for k, v in check(run).items()],
    }


@app.get("/api/tamper/{case_id}")
def tamper(case_id: str) -> dict:
    log = audit_log(_run(case_id, "current"))
    i = len(log) // 2
    log[i] = {**log[i], "note": "edited after the fact"}
    return {"edited_record": i + 1, "action": log[i]["action"], "first_bad_record": (verify_log(log) or 0) + 1, "records": len(log)}


@app.post("/api/rewrite/{case_id}")
def post_rewrite(case_id: str, request: Request, candidate: str = "current") -> dict:
    return rewrite(_run(case_id, candidate), request.client.host if request.client else "")


@app.get("/api/bad-replies/{case_id}")
def get_bad_replies(case_id: str) -> list[dict]:
    return bad_replies(_run(case_id, "current"))


@app.get("/api/gate")
def gate(candidate: str = "current") -> dict:
    if candidate not in CANDIDATES:
        raise HTTPException(404, "unknown release candidate")
    return release_gate(candidate)
