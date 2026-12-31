from importlib import resources
from typing import Annotated

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, StringConstraints

from .check import evaluate
from .graph import DATA, PERMISSIONS
from .samples import SAMPLES

WEB = resources.files("permcheck").joinpath("web")
app = FastAPI(title="Integration permission check", docs_url=None, redoc_url=None, openapi_url=None)


class CheckRequest(BaseModel):
    automation: str = Field(max_length=40)
    held: list[Annotated[str, StringConstraints(max_length=80)]] | None = Field(default=None, max_length=30)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/automations")
def automations():
    return {
        "source": DATA["source"],
        "downloaded": DATA["downloaded"],
        "automations": [
            {"id": key, "title": s["title"], "does": s["does"], "asks": [PERMISSIONS[n]["title"] for n in s["asks"]]}
            for key, s in SAMPLES.items()
        ],
    }


@app.post("/api/check")
def check(request: CheckRequest):
    sample = SAMPLES.get(request.automation)
    if sample is None:
        raise HTTPException(422, "There is no sample automation with that name.")
    try:
        result = evaluate(sample, request.held)
    except KeyError:
        raise HTTPException(422, "That permission is not in this page's cut of the list.") from None
    del result["permissions_known"]
    return result


@app.get("/")
def index():
    return FileResponse(WEB / "index.html")


app.mount("/static", StaticFiles(directory=str(WEB)), name="static")
