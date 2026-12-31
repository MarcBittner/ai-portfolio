"""HTTP layer. The browser holds the setup; the server keeps nothing."""

from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from pydantic import BaseModel, Field

from golive import data, engine

app = FastAPI(title="Client go-live desk", docs_url=None, redoc_url=None, openapi_url=None)
STATIC = Path(__file__).parent / "static"
MAX_BODY = 200_000


class FieldSpec(BaseModel):
    name: str = Field(pattern=r"^[a-z][a-z0-9_]{0,39}$")
    type: Literal["id", "text", "date", "money"]
    required: bool = True
    labels: list[Annotated[str, Field(max_length=60)]] = Field(max_length=10)


class Doc(BaseModel):
    id: str = Field(max_length=60)
    title: str = Field(max_length=80)
    text: str = Field(min_length=1, max_length=5000)
    expected: dict[str, Annotated[str, Field(max_length=200)]] | None = None


class Setup(BaseModel):
    fields: list[FieldSpec] = Field(min_length=1, max_length=12)
    docs: list[Doc] = Field(min_length=1, max_length=12)

    def plain(self) -> tuple[list[dict], list[dict]]:
        names = [f.name for f in self.fields]
        if len(set(names)) != len(names):
            raise HTTPException(422, "fields: two fields have the same name.")
        return [f.model_dump() for f in self.fields], [d.model_dump() for d in self.docs]


class Check(BaseModel):
    fields: list[FieldSpec] = Field(min_length=1, max_length=12)
    doc: Doc
    answer: str = Field(max_length=20_000)


@app.middleware("http")
async def limit_and_harden(request: Request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit() or int(size) > MAX_BODY:
            return JSONResponse({"detail": "body: too large or of unknown length."}, 413)
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Content-Security-Policy"] = "default-src 'self'; style-src 'self' 'unsafe-inline'"
    return response


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/app.js")
def script():
    return FileResponse(STATIC / "app.js", media_type="text/javascript")


@app.get("/api/setup")
def setup():
    return {"fields": data.FIELDS, "docs": data.DOCS, "fix_labels": data.FIX_LABELS, "pass_mark": engine.PASS_MARK}


def _run(body: Setup) -> tuple[list[dict], dict]:
    fields, docs = body.plain()
    return fields, engine.score(fields, docs, [engine.read(fields, d["text"]) for d in docs])


@app.post("/api/run")
def run(body: Setup):
    return _run(body)[1]


@app.post("/api/runbook", response_class=PlainTextResponse)
def runbook(body: Setup):
    return engine.runbook(*_run(body))


@app.post("/api/prompt")
def prompt(body: Check):
    return {"prompt": engine.prompt([f.model_dump() for f in body.fields], body.doc.text)}


@app.post("/api/check")
def check(body: Check):
    fields = [f.model_dump() for f in body.fields]
    doc = body.doc.model_dump()
    try:
        answer = engine.parse_answer(body.answer)
    except ValueError as e:
        raise HTTPException(422, f"answer: {e}") from None
    return engine.score(fields, [doc], [engine.from_answer(fields, answer, doc["text"])])
