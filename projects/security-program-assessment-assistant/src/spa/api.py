import json
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from spa import __version__, evaluation, narrate
from spa.catalog import CONTROLS, FRAMEWORKS, OWNERS
from spa.plan import assess

STATIC = Path(__file__).parent / "static"
DATA = Path(__file__).parent / "data"
app = FastAPI(title="security-program-assessment-assistant", version=__version__)


class PlanRequest(BaseModel):
    intake: dict
    config: str = Field(default="", max_length=40000)
    progress: dict = Field(default_factory=dict)


class NarrateRequest(PlanRequest):
    kind: str = Field(pattern="^(summary|explain)$")
    finding: int = 0


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return (fwd.split(",")[0].strip() or (request.client.host if request.client else ""))[:64]


def _assess(req: PlanRequest) -> dict:
    try:
        return assess(req.intake, req.config, req.progress)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    except (KeyError, TypeError, AttributeError) as e:
        raise HTTPException(422, f"Malformed intake: {e}") from e


@app.get("/health")
def health():
    return {"status": "ok", "version": __version__}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/sample")
def sample():
    return {"intake": json.loads((DATA / "intake.json").read_text()), "config": (DATA / "bundle.txt").read_text(),
            "frameworks": FRAMEWORKS, "owners": {k: v[0] for k, v in OWNERS.items()},
            "questions": {k: {"question": c["question"], "title": c["title"], "domain": c["domain"]}
                          for k, c in CONTROLS.items()}}


@app.post("/api/assess")
def assess_endpoint(req: PlanRequest):
    return _assess(req)


@app.post("/api/narrate")
def narrate_endpoint(req: NarrateRequest, request: Request):
    a = _assess(req)
    if req.kind == "summary":
        return narrate.narrate_summary(a, _visitor(request))
    if not 0 <= req.finding < len(a["findings"]):
        raise HTTPException(422, "No such finding")
    return narrate.explain_finding(a["findings"][req.finding], _visitor(request))


@app.get("/api/eval")
def eval_endpoint():
    return evaluation.run()
