import secrets
from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException, Response
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from caregate import feeds, pipeline, policy

app = FastAPI(title="Care data API", version="1.0")
STATIC = Path(__file__).with_name("static")
RUNS: OrderedDict[str, dict] = OrderedDict()
MAX_RUNS = 200


class RunRequest(BaseModel):
    batch: str
    note: str = Field(default="", max_length=200)


@app.get("/health")
def health() -> dict:
    pipeline.last_good()
    return {"status": "ok"}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/batches")
def batches() -> dict:
    return {
        "batches": [{"id": k, "title": t, "what": w} for k, (t, w) in feeds.BATCHES.items()],
        "advocates": feeds.ADVOCATES,
        "tasks": pipeline.TASKS,
    }


@app.post("/api/run")
def run(req: RunRequest) -> dict:
    if req.batch not in feeds.BATCHES:
        raise HTTPException(422, "unknown batch")
    result = pipeline.run(req.batch, req.note)
    run_id = secrets.token_urlsafe(9)
    RUNS[run_id] = {"published": result.pop("published"), "batch_date": result["batch_date"]}
    while len(RUNS) > MAX_RUNS:
        RUNS.popitem(last=False)
    return {"run_id": run_id, "held": RUNS[run_id]["published"] is None, **result}


def _serving(run_id: str | None) -> tuple[dict, dict]:
    """What the API serves after a run: that night if it passed, otherwise the last good night."""
    if run_id is None:
        return pipeline.last_good(), {"data_as_of": feeds.LAST_GOOD, "newer_night_held": False}
    if run_id not in RUNS:
        raise HTTPException(404, "that run has expired, run the night again")
    saved = RUNS[run_id]
    if saved["published"] is None:
        return pipeline.last_good(), {"data_as_of": feeds.LAST_GOOD, "newer_night_held": True}
    return saved["published"], {"data_as_of": saved["batch_date"], "newer_night_held": False}


@app.get("/api/v1/patients")
def patients(
    response: Response,
    run: str | None = None,
    x_role: str = Header(default=""),
    x_advocate_id: str | None = Header(default=None),
) -> dict:
    published, meta = _serving(run)
    response.headers["Cache-Control"] = "private, no-store"
    try:
        rows = policy.patients(published, x_role, x_advocate_id)
    except policy.Refused as why:
        raise HTTPException(403, str(why)) from None
    return {**meta, "role": x_role, "count": len(rows), "rows": rows}


@app.get("/api/v1/patients/{patient_id}")
def patient(
    patient_id: str,
    response: Response,
    run: str | None = None,
    x_role: str = Header(default=""),
    x_advocate_id: str | None = Header(default=None),
) -> dict:
    published, meta = _serving(run)
    response.headers["Cache-Control"] = "private, no-store"
    if x_role != "care_advocate":
        raise HTTPException(403, "only a care_advocate reads a single patient record")
    try:
        rows = policy.patients(published, x_role, x_advocate_id)
    except policy.Refused as why:
        raise HTTPException(403, str(why)) from None
    for row in rows:
        if row["patient_id"] == patient_id:
            return {**meta, **row}
    raise HTTPException(403, "that patient is not on this advocate's caseload")
