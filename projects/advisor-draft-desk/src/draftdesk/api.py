from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import checks, writer
from .data import ADVISORS, DRAFTS, SECTIONS, TODAY

app = FastAPI(title="Advisor draft desk", docs_url=None, redoc_url=None, openapi_url=None)
PAGE = Path(__file__).parent / "static" / "index.html"
Text = Annotated[str, Field(max_length=1500)]
Who = Literal["rowan", "mika", "dele"]


class Draft(BaseModel):
    advisor: Who
    draft: dict[Literal["headline", "about", "trips", "reviews", "photos", "footer"], Text]


class Approval(Draft):
    approver: str = Field(default="", max_length=80)
    reviewed: str = Field(default="", max_length=20)
    waivers: dict[str, Annotated[str, Field(max_length=200)]] = Field(default_factory=dict, max_length=50)


class Ask(BaseModel):
    advisor: Who
    live: bool = False


@app.exception_handler(RequestValidationError)
async def invalid(_: Request, exc: RequestValidationError):
    e = exc.errors()[0]
    field = ".".join(str(p) for p in e["loc"][1:])
    return JSONResponse({"error": f"{field}: {e['msg']}"}, status_code=422)


def state(advisor: str, draft: dict) -> dict:
    return {"draft": draft, "findings": checks.review(advisor, draft),
            "fingerprint": checks.fingerprint(advisor, draft)}


@app.get("/")
def page():
    return FileResponse(PAGE)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/start")
def start():
    return {"today": TODAY, "sections": SECTIONS, "advisors": ADVISORS}


@app.post("/api/draft")
def draft(body: Ask, request: Request):
    if body.live:
        visitor = request.headers.get("cf-connecting-ip") or (request.client.host if request.client else "")
        text, source, note = writer.live(body.advisor, visitor)
    else:
        text, source, note = DRAFTS["A"][body.advisor], "Scripted draft", ""
    return {**state(body.advisor, text), "source": source, "note": note}


@app.post("/api/check")
def check(body: Draft):
    return state(body.advisor, dict(body.draft))


@app.post("/api/publish")
def publish(body: Approval):
    result = checks.publish(body.advisor, dict(body.draft), body.approver, body.reviewed, body.waivers)
    return JSONResponse(result, status_code=200 if result["published"] else 409)


@app.get("/api/scorecard")
def scorecard(limit: int = 10):
    return checks.scorecard(DRAFTS, max(0, min(100, limit)))
