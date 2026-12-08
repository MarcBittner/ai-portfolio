"""FastAPI service: run models in the sandbox, read the audit record, run the red-team suite."""
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from model_eval_sandbox import __version__, heldout, narrate, redteam
from model_eval_sandbox.sandbox import NETNS
from model_eval_sandbox.service import Service

STATIC = Path(__file__).parent / "static"
svc = Service()
app = FastAPI(title="model-eval-sandbox", version=__version__,
              description="Isolated, audited evaluation of a customer model.")


class RunReq(BaseModel):
    name: str = Field(min_length=1, max_length=40, pattern=r"^[A-Za-z0-9_-]+$")
    kind: str = Field(pattern="^(weights|api)$")
    source: str = Field(min_length=10, max_length=20000)


def visitor(req: Request) -> str:
    fwd = req.headers.get("x-forwarded-for", "")
    return (fwd.split(",")[0].strip() or (req.client.host if req.client else ""))


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "netns": NETNS, "audit_events": len(svc.audit.rows())}


@app.get("/api/models")
def models() -> list[dict]:
    return svc.public_models()


@app.get("/api/heldout")
def heldout_preview() -> dict:
    return {"n": len(svc.items), "labels": heldout.LABELS, "modalities": heldout.MODALITIES,
            "preview": svc.items[:3], "note": "synthetic text; labels never enter the sandbox"}


@app.post("/api/run")
def run(body: RunReq, req: Request) -> dict:
    return svc.run(body.name, body.kind, body.source, visitor=visitor(req))


@app.post("/api/run/{name}")
def run_sample(name: str, req: Request) -> dict:
    m = svc.models.get(name)
    if not m:
        raise HTTPException(404, "unknown model")
    return svc.run(m["name"], m["kind"], m["source"], visitor=visitor(req))


@app.get("/api/runs/{run_id}")
def get_run(run_id: str) -> dict:
    run = svc.audit.get_run(run_id)
    if not run:
        raise HTTPException(404, "unknown run")
    events = svc.audit.rows(run_id)
    return {"run": run, "events": events}


@app.post("/api/runs/{run_id}/narrate")
def narrate_run(run_id: str, req: Request) -> dict:
    run = svc.audit.get_run(run_id)
    if not run:
        raise HTTPException(404, "unknown run")
    events = svc.audit.rows(run_id)
    end = next(e for e in events if e["kind"] == "run.end")["detail"]
    rec = {"model": run["model"], "status": run["status"], "events": events, "accuracy": end["accuracy"],
           "wall_ms": end["wall_ms"]}
    return narrate.narrate(rec, visitor(req))


@app.post("/api/redteam")
def red_team(req: Request) -> dict:
    return redteam.run_suite(svc, visitor(req))


@app.post("/api/onboard")
def onboard(body: RunReq, req: Request) -> dict:
    return svc.onboard(body.name, body.kind, body.source, visitor(req))


@app.get("/api/eval")
def eval_table() -> dict:
    return svc.leaderboard()


@app.get("/api/audit/verify")
def verify(tamper: int | None = None) -> dict:
    return svc.audit.tamper_demo(tamper) if tamper else svc.audit.verify()


@app.get("/api/audit/head")
def head() -> dict:
    rows = svc.audit.rows()
    return {"length": len(rows), "last_seq": rows[-1]["seq"] if rows else 0}


@app.post("/api/audit/try-edit/{seq}")
def try_edit(seq: int) -> dict:
    return {"seq": seq, "result": svc.audit.try_edit(seq)}


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
