from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from replaycheck import __version__, core, explain

HERE = Path(__file__).parent
app = FastAPI(title="hermetic-build-replay-checker", version=__version__)


class Explain(BaseModel):
    scenario: str
    use_model: bool = False
    simulate_bad: bool = False


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "scenarios": len(core.SCENARIOS)}


@app.get("/api/scenarios")
def scenarios() -> list[dict]:
    return [{"id": s.id, "title": s.title, "story": s.story} for s in core.SCENARIOS]


@app.get("/api/replay/{scenario_id}")
def replay(scenario_id: str) -> dict:
    if scenario_id not in core.BY_ID:
        raise HTTPException(404, "unknown scenario")
    return core.replay(scenario_id)


@app.post("/api/explain")
def explain_it(body: Explain, request: Request) -> dict:
    if body.scenario not in core.BY_ID:
        raise HTTPException(404, "unknown scenario")
    visitor = request.headers.get("x-visitor-id", "")
    return explain.explain(core.replay(body.scenario), body.use_model, body.simulate_bad, visitor)


@app.get("/api/eval")
def evaluate() -> dict:
    return core.evaluate()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(HERE / "static" / "index.html")
