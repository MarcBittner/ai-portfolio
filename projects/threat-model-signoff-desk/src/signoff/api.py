from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import core, drafter

app = FastAPI(title="Threat model sign-off desk")


class Draft(BaseModel):
    component: str = Field("", max_length=40)
    title: str = Field(max_length=120)
    effect: str = Field("", max_length=300)
    fix: str = Field("", max_length=300)
    likelihood: int = 3
    evidence: dict[str, bool] = {}
    source: str = Field("AI draft", max_length=60)


class Review(BaseModel):
    facts: dict[str, dict[str, bool]] = {}
    drafts: list[Draft] = Field([], max_length=40)
    decisions: dict[str, dict[str, str]] = {}


class Ask(BaseModel):
    component: str = Field(max_length=40)
    facts: dict[str, dict[str, bool]] = {}
    use_model: bool = True


@app.exception_handler(core.Refused)
def refused(_: Request, e: core.Refused):
    return JSONResponse({"detail": str(e)}, status_code=409)


@app.get("/")
def index():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/start")
def start():
    return {"client": core.CLIENT, "flags": core.FLAGS,
            "components": {k: {f: v[f] for f in ("name", "data", "calls")} for k, v in core.COMPONENTS.items()}}


@app.post("/api/review")
def review(r: Review):
    return core.evaluate(r.facts, [d.model_dump() for d in r.drafts], r.decisions)


@app.post("/api/draft")
def draft(a: Ask, request: Request):
    return drafter.draft(a.component, core.facts_with(a.facts), request.client.host if request.client else "", a.use_model)
