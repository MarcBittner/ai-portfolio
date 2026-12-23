import json
import os
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from cutovergate import gate

app = FastAPI(title="Measure cutover gate")
STATIC = Path(__file__).parent / "static"


class Release(BaseModel):
    match_by_person: bool = False
    include_type_1: bool = False
    reason: str = Field("", max_length=300)


@lru_cache(maxsize=1)
def results() -> dict:
    path = Path(os.environ.get("RESULTS_PATH", "results.json"))
    if path.exists():
        return json.loads(path.read_text())
    from cutovergate.build import build

    return build()


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "variants": len(results()["variants"])}


@app.post("/api/evaluate")
def evaluate(release: Release) -> dict:
    return gate.evaluate(results(), release.match_by_person, release.include_type_1, release.reason)


@app.post("/api/promote")
def promote(release: Release) -> dict:
    verdict = evaluate(release)
    if not verdict["ready"]:
        failed = sum(not c["passed"] for c in verdict["checks"])
        raise HTTPException(409, f"Blocked. Open causes: {len(verdict['blockers'])}. Failing tests: {failed}.")
    return {"promoted": True, "from": "UAT", "to": "PRD", "update": verdict["update"]}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
