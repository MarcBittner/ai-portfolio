"""FastAPI service that runs the workflow in prototype or production mode."""

from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from awslab import __version__, llm, workflow

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="aws-llm-workflow-prototype-lab", version=__version__)


class RunReq(BaseModel):
    mode: str = "prototype"
    model: bool = False


@app.get("/health")
def health():
    return {"status": "ok", "version": __version__, "gateway": bool(llm.GATEWAY)}


@app.get("/api/stages")
def stages():
    return {
        "stages": [{"service": s, "does": d, "call": c} for s, d, c in workflow.STAGES],
        "manual_minutes_per_report": workflow.MANUAL_MIN_PER_REPORT,
    }


@app.post("/api/run")
def run(req: RunReq, x_visitor_id: str = Header(default="")):
    if req.mode not in ("prototype", "production"):
        raise HTTPException(422, "mode must be prototype or production")
    res = workflow.run(req.mode)
    res["cost"] = workflow.prices(res["stored"])
    res["brief"] = {
        "text": llm.rules_brief(res),
        "source": "rules",
        "status": "code-written briefing",
        "rejected": [],
    }
    if req.model:
        try:
            b = llm.brief(res, x_visitor_id)
        except llm.GatewayUnavailable as e:
            res["brief"]["status"] = f"model unavailable ({e}); showing the code-written briefing"
        else:
            if b["problems"]:
                res["brief"]["status"] = (
                    "model text rejected by the checks; showing the code-written briefing"
                )
                res["brief"]["rejected"] = b["problems"]
            else:
                res["brief"] = {
                    "text": b["text"],
                    "source": "model",
                    "rejected": [],
                    "status": f"worded by {b['label'] or 'a model'} ({b['tier']} tier); every number checked",
                }
    return res


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")
