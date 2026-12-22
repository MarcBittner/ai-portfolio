from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import engine, llm
from .data import SYSTEM, WORKFLOWS

app = FastAPI(title="ai-tool-lesson-studio")
INDEX = Path(__file__).parent / "static" / "index.html"


class RunBody(BaseModel):
    workflow: str
    case_id: str


class Entry(BaseModel):
    output: str = Field(max_length=4000)
    source: str = Field(default="pasted by you", max_length=200)


class PackageBody(BaseModel):
    workflow: str
    tool: str = Field(default="the assistant", max_length=80)
    entries: dict[str, Entry]


class DraftBody(PackageBody):
    draft: str = Field(max_length=6000)


def workflow_or_404(name: str) -> dict:
    if name not in WORKFLOWS:
        raise HTTPException(404, "unknown workflow")
    return WORKFLOWS[name]


def build(body: PackageBody) -> dict:
    workflow_or_404(body.workflow)
    results = engine.score(body.workflow, {k: e.output for k, e in body.entries.items()})
    if not results:
        raise HTTPException(422, "Test at least one input first: there is nothing to teach yet.")
    for r in results:
        r["source"] = body.entries[r["id"]].source
    source = "outputs from: " + "; ".join(sorted({r["source"] for r in results}))
    tool = body.tool.strip() or "the assistant"
    return {"results": results, **engine.package(body.workflow, tool, results, source)}


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(INDEX)


@app.get("/api/workflows")
def workflows():
    return WORKFLOWS


@app.post("/api/run")
def run(body: RunBody, request: Request):
    wf = workflow_or_404(body.workflow)
    case = next((c for c in wf["cases"] if c["id"] == body.case_id), None)
    if not case:
        raise HTTPException(404, "unknown input")
    visitor = request.client.host if request.client else ""
    try:
        reply = llm.chat(SYSTEM, f"{wf['task']}\n\n{case['input']}", max_tokens=120, visitor=visitor)
    except llm.Unavailable as e:
        raise HTTPException(503, f"No live model right now ({e}). Load the sample output or paste your own.") from e
    return {"output": reply.text.strip(), "source": f"live model, {reply.source}"}


@app.post("/api/package")
def package(body: PackageBody):
    return build(body)


@app.post("/api/check-draft")
def check_draft(body: DraftBody):
    built = build(body)
    return {"sentences": engine.check_draft(body.draft, built["results"], built["scope"])}
