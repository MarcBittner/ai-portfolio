from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import agent, doctor, evaluate, handoff, llm, sites

app = FastAPI(title="agent-onsite-rollout-desk")
STATIC = Path(__file__).parent / "static"


class Deployment(BaseModel):
    """Stateless: the config is rebuilt from the site, the broken things and the applied fixes."""

    site: str = "cloud"
    faults: list[str] = []
    fixed: list[str] = []
    use_model: bool = True


def _config(d: Deployment) -> dict:
    if d.site not in sites.SITES or any(f not in sites.FAULTS for f in d.faults + d.fixed):
        raise HTTPException(422, "unknown site or fault")
    cfg = sites.site_config(d.site)
    for fault in dict.fromkeys(d.faults):
        cfg = sites.apply_fault(cfg, fault)
    for fault in d.fixed:
        cfg = doctor.apply_fix(cfg, fault)
    return cfg


def _visitor(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    return forwarded or (request.client.host if request.client else "")


@app.get("/health")
def health():
    return {"ok": True, "gateway": llm.available()}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/options")
def options():
    return {"task": sites.TASK,
            "sites": {k: {"label": v["label"], "customer": v["customer"]}
                      for k, v in sites.SITES.items()},
            "faults": {k: {"title": v["title"]} for k, v in sites.FAULTS.items()}}


@app.post("/run")
def run(d: Deployment, request: Request):
    cfg = _config(d)
    result = agent.run(cfg, d.use_model, _visitor(request))
    result["diagnosis"] = doctor.diagnose(result, d.use_model, _visitor(request))
    result["bundle"] = handoff.bundle(d.site, cfg)
    return result


@app.get("/eval")
def eval_report():
    return evaluate.run_eval()
