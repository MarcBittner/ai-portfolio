from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from appsec_orch import __version__, llm
from appsec_orch.chains import build
from appsec_orch.core import evaluate_findings, naive_baseline, run_pipeline
from appsec_orch.data import ENTRYPOINTS, RAW, REPO, STACK, TREE
from appsec_orch.evaluate import evaluate
from appsec_orch.kyverno import for_findings

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="appsec-scanner-orchestration", version=__version__)


class ExplainReq(BaseModel):
    id: str


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (request.client.host if request.client else "")


@app.get("/health")
def health():
    return {"ok": True, "version": __version__, "gateway": bool(llm.gateway_url())}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/target")
def target():
    return {"repo": REPO, "stack": STACK, "tree": TREE, "entrypoints": ENTRYPOINTS,
            "scanners": {k: len(v) if isinstance(v, list) else sum(len(x) for x in v.values()) for k, v in RAW.items()}}


@app.post("/api/scan")
def scan():
    p = run_pipeline()
    f = p["findings"]
    per_tool: dict[str, int] = {}
    for r in p["raw"]:
        per_tool[r["tool"]] = per_tool.get(r["tool"], 0) + 1
    return {"per_tool": per_tool, "raw_count": len(p["raw"]), "findings": f, "chains": build(f),
            "policies": for_findings(f), "orchestrated": evaluate_findings(f), "naive": naive_baseline(p["raw"])}


@app.get("/api/evaluate")
def eval_():
    return evaluate()


@app.post("/api/explain")
def explain(req: ExplainReq, request: Request):
    f = next((x for x in run_pipeline()["findings"] if x["id"] == req.id), None)
    if f is None:
        raise HTTPException(404, "unknown finding")
    fallback = f"{f['title']} in {f['path']}. {' '.join(f['reasons'])}. Fix: {f['fix']}"
    return llm.chat("You write a two-sentence developer note for a security finding. Use only the facts given.",
                    f"Finding: {f['title']} ({f['category']}) in {f['path']}:{f['line']}. Triage: {f['status']}. "
                    f"Reasons: {'; '.join(f['reasons'])}. Fix: {f['fix']}", fallback, visitor=_visitor(request))
