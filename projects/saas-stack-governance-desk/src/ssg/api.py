from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from ssg import __version__
from ssg.core import assess
from ssg.sample import APPS, OWNERS

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="saas-stack-governance-desk", version=__version__)


class AssessRequest(BaseModel):
    apps: list[dict] = Field(max_length=200)


@app.get("/health")
def health():
    return {"status": "ok", "version": __version__}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/sample")
def sample():
    return {"apps": APPS, "owners": OWNERS}


@app.post("/api/assess")
def assess_endpoint(req: AssessRequest):
    try:
        return assess(req.apps)
    except (ValueError, TypeError) as e:
        raise HTTPException(422, str(e)) from e
