"""FastAPI app: run the gate on a pull request, manage exceptions, view the evidence log and the eval."""
import json
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from . import __version__, core, gateway
from .evaluate import load_baseline, run

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="pr-security-exception-gate", version=__version__)
LOG = core.EvidenceLog()


class Exc(BaseModel):
    finding: str
    owner: str = ""
    reason: str = ""
    ticket: str = ""
    expires: str | None = None
    expires_in_days: int | None = Field(default=None, ge=-3650, le=3650)


class GateIn(BaseModel):
    pr: str
    exceptions: list[Exc] = Field(default_factory=list, max_length=20)
    engine: str = Field(default="offline", pattern="^(offline|llm)$")


def _visitor(req: Request) -> str:
    return (req.headers.get("x-forwarded-for") or (req.client.host if req.client else "")).split(",")[0].strip()


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "prs": len(core.PRS), "evidence_records": len(LOG.records)}


@app.get("/api/config")
def config() -> dict:
    d = core.DATA
    return {"title": d["title"], "tagline": d["tagline"], "intro": d["intro"], "policy": d["policy"],
            "guided": d["guided"], "prs": d["prs"], "llm_gateway": gateway.configured(),
            "baseline": load_baseline()["overall"]}


@app.post("/api/gate")
def gate(body: GateIn, req: Request) -> dict:
    if body.pr not in core.PRS:
        raise HTTPException(404, "unknown pull request")
    res = core.gate(body.pr, [e.model_dump() for e in body.exceptions])
    res["narrative"] = {"source": "offline", "text": core.offline_narrative(res)}
    if body.engine == "llm" and res["verdict"] == "fail":
        try:
            text, tier, label = gateway.chat(core.SYSTEM, core.build_prompt(res), _visitor(req))
            res["llm"] = {"ok": True, "text": text, "tier": tier, "label": label,
                          **core.verify(text, set(res["blocking"]))}
        except gateway.GatewayError as e:
            res["llm"] = {"ok": False, "error": str(e)}
    elif body.engine == "llm":
        res["llm"] = {"ok": False, "error": f"model not called: the code verdict is {res['verdict']}, nothing to explain"}
    res["evidence"] = LOG.append(res)
    return res


@app.get("/api/evidence")
def evidence() -> dict:
    return {"records": LOG.records[-50:][::-1], "total": len(LOG.records), "chain_ok": LOG.verify_chain()}


@app.get("/api/evidence.jsonl")
def evidence_jsonl() -> PlainTextResponse:
    body = "\n".join(json.dumps(r, sort_keys=True) for r in LOG.records) + "\n"
    return PlainTextResponse(body, headers={"content-disposition": "attachment; filename=gate-evidence.jsonl"})


@app.get("/api/eval")
def eval_() -> dict:
    return {**run(), "baseline": load_baseline()["overall"]}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
