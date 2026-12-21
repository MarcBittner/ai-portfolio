from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from launch_desk import __version__, catalog, decide

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="wellness-launch-decision-desk", version=__version__)


class CheckReq(BaseModel):
    done: bool


@app.get("/health")
def health():
    return {"status": "ok", "version": __version__}


@app.get("/api/features")
def features():
    return {"features": [decide.decide(f) for f in catalog.FEATURES],
            "rules": {"min_per_arm": catalog.MIN_PER_ARM, "alpha": catalog.ALPHA,
                      "optout_guardrail_points": catalog.GUARDRAIL_MAX_RISE * 100},
            "checklist": [{"key": k, "label": label} for k, label in catalog.CHECKLIST]}


def _get(fid: str) -> dict:
    f = catalog.BY_ID.get(fid)
    if not f:
        raise HTTPException(404, f"unknown feature {fid}")
    return f


@app.get("/api/features/{fid}")
def feature(fid: str):
    f = _get(fid)
    return {**decide.decide(f), "rollout": decide.rollout(f), "checklist": f["checklist"]}


@app.post("/api/features/{fid}/checklist/{key}")
def tick(fid: str, key: str, req: CheckReq):
    f = _get(fid)
    if key not in f["checklist"]:
        raise HTTPException(404, f"unknown checklist item {key}")
    scratch = {**f, "checklist": {**f["checklist"], key: req.done}}
    return {**decide.decide(scratch), "rollout": decide.rollout(scratch),
            "checklist": scratch["checklist"]}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")
