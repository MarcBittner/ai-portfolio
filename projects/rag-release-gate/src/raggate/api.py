from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import core, model, sample

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="RAG release gate", docs_url=None, redoc_url=None, openapi_url=None)


class Config(BaseModel):
    chunk_words: int = Field(60, ge=15, le=400)
    method: Literal["bm25", "vector", "hybrid"] = "bm25"
    top_k: int = Field(2, ge=1, le=8)
    rerank: bool = False
    floor: float = Field(0.35, ge=0, le=1.5)
    price_in: float = Field(3.0, ge=0, le=1000)
    price_out: float = Field(15.0, ge=0, le=1000)


class Minimum(BaseModel):
    retrieval: int = Field(90, ge=0, le=100)
    answers: int = Field(60, ge=0, le=100)
    refusals: int = Field(90, ge=0, le=100)


class Texts(BaseModel):
    documents: str = Field(max_length=30000)
    questions: str = Field(max_length=6000)


class Compare(Texts):
    live: Config
    candidate: Config
    minimum: Minimum


class Ask(BaseModel):
    documents: str = Field(max_length=30000)
    question: str = Field(min_length=1, max_length=300)
    config: Config


def bad(message: str) -> JSONResponse:
    return JSONResponse({"error": message}, status_code=422)


@app.exception_handler(RequestValidationError)
async def invalid(_: Request, exc: RequestValidationError):
    first = exc.errors()[0]
    return bad(f"{'.'.join(str(p) for p in first['loc'][1:]) or 'request'}: {first['msg']}")


@app.exception_handler(ValueError)
async def wrong(_: Request, exc: ValueError):
    return bad(str(exc))


@app.middleware("http")
async def limit(request: Request, call_next):
    length = request.headers.get("content-length", "0")
    if not length.isdigit() or int(length) > 200_000:
        return JSONResponse({"error": "request: too large"}, status_code=413)
    return await call_next(request)


@app.get("/health", response_class=PlainTextResponse)
def health():
    return "ok"


@app.get("/api/sample")
def get_sample():
    return {
        "documents": sample.DOCS,
        "questions": sample.QUESTIONS,
        "live": Config(method="vector", floor=0.55).model_dump(),
        "candidate": Config(method="vector", floor=0.55, chunk_words=25, top_k=1).model_dump(),
        "fix": Config(method="hybrid", floor=0.55, chunk_words=100).model_dump(),
        "minimum": Minimum().model_dump(),
    }


@app.post("/api/compare")
def compare(body: Compare):
    live = core.run(body.documents, body.questions, body.live.model_dump())
    new = core.run(body.documents, body.questions, body.candidate.model_dump())
    return {"live": live, "candidate": new, "gate": core.gate(live, new, body.minimum.model_dump())}


@app.post("/api/ask")
def ask(body: Ask, request: Request):
    cfg = body.config
    index = core.Index(core.chunk(core.parse_docs(body.documents), cfg.chunk_words))
    passages = index.search(body.question, cfg.method, cfg.top_k, cfg.rerank)
    if not passages:
        return {"passages": [], "reply": "", "problem": "No passage matches, so no model was asked.", "checks": []}
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0].strip()[:60] or "local"
    reply, problem = model.ask(body.question, passages, visitor)
    return {"passages": passages, "reply": reply, "problem": problem, "checks": core.grounding(reply, passages)}


@app.get("/")
def home():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
