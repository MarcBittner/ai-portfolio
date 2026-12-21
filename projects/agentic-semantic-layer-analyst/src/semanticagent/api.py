import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import agent, data, evals
from . import semantic as sl

app = FastAPI(title="agentic-semantic-layer-analyst")
CON = data.build()
STATIC = Path(os.environ.get("STATIC_DIR", Path(__file__).resolve().parents[2] / "web" / "dist"))

STANDARDS = [
    {"id": "layer", "rule": "The model never writes SQL", "how": "Plans name a metric and dimensions; semantic.compile_query builds parameterised SQL and rejects any other name."},
    {"id": "validate", "rule": "Every plan is validated before it runs", "how": "A model plan that names anything unknown is rejected and the rule planner answers, labelled."},
    {"id": "ground", "rule": "Answers are grounded", "how": "Every figure in an answer must appear in the returned rows; the check runs on each request."},
    {"id": "refuse", "rule": "Out-of-scope questions are refused, not guessed", "how": "Churn, forecasts and anything destructive return a refusal and execute nothing."},
    {"id": "gate", "rule": "Evaluation is a release gate", "how": f"{len(evals.CASES)} labelled cases, independent expected values, gate at {int(evals.GATE * 100)}%; CI fails below it."},
    {"id": "review", "rule": "Design decisions are written down", "how": "docs/standards.md holds the review checklist and the decision log a pod follows."},
]


class Ask(BaseModel):
    question: str = Field(min_length=3, max_length=300)
    use_model: bool = False


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/catalog")
def catalog():
    return sl.catalog()


@app.post("/api/ask")
def ask(body: Ask, request: Request):
    visitor = request.headers.get("cf-connecting-ip") or (request.client.host if request.client else "")
    return agent.run(CON, body.question, body.use_model and bool(os.environ.get("LLM_GATEWAY_URL")), visitor)


@app.get("/api/eval")
def run_eval():
    return evals.run(CON)


@app.get("/api/standards")
def standards():
    return {"standards": STANDARDS, "model_available": bool(os.environ.get("LLM_GATEWAY_URL"))}


if STATIC.is_dir():
    app.mount("/assets", StaticFiles(directory=STATIC / "assets"), name="assets")

    @app.get("/")
    def index():
        return FileResponse(STATIC / "index.html")
