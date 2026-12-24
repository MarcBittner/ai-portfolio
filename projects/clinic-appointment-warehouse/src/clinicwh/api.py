import threading
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import insights, mapping, pipeline

app = FastAPI(title="clinic-appointment-warehouse")
STATIC = Path(__file__).parent / "static"
BUILDING = threading.Lock()


class State(BaseModel):
    """The visitor's choices travel with each request, so one visitor never changes another's numbers."""
    late: bool = False
    mapping: dict[str, str] = Field(default_factory=dict, max_length=len(pipeline.FIELDS))


def approved(state: State) -> dict[str, str] | None:
    if not state.mapping:
        return None
    failed = [c["field"] for c in mapping.check(state.mapping) if not c["ok"]]
    if failed:
        raise HTTPException(409, f"Mapping not loaded. These fields fail their test: {', '.join(failed)}")
    return {f: state.mapping[f] for f in pipeline.FIELDS}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/sources")
def sources():
    columns, data = mapping.profile()
    return {"sources": [{"name": n, "file": f, "kind": k, "sample": _sample(n)} for n, f, k in pipeline.SOURCES],
            "fields": mapping.MEANING, "columns": columns, "masked": mapping.masked_samples(columns, data)}


def _sample(name: str) -> list[dict]:
    hide = {"PatientName", "full_name", "patient_name", "Pt"}
    return [{k: ("(name)" if k in hide else v) for k, v in row.items()} for _, row in pipeline.records(name)[:2]]


@app.post("/api/run")
def run(state: State):
    chosen = approved(state)
    with BUILDING:
        return pipeline.summary(state.late, chosen)


@app.post("/api/report/{name}")
def report(name: str, state: State):
    if name not in pipeline.REPORTS:
        raise HTTPException(404, "No such report")
    chosen = approved(state)
    with BUILDING:
        return pipeline.report(name, state.late, chosen)


@app.post("/api/insights")
def model_and_ab(state: State):
    chosen = approved(state)
    with BUILDING:
        return insights.insights(state.late, chosen)


@app.post("/api/mapping/propose")
def propose(request: Request):
    visitor = request.headers.get("cf-connecting-ip") or (request.client.host if request.client else "")
    return mapping.propose(visitor)


@app.post("/api/mapping/check")
def check(state: State):
    return {"checks": mapping.check(state.mapping)}
