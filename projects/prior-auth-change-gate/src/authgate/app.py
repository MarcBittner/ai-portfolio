from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse

from . import changes, policy

app = FastAPI(title="Prior auth change gate")
PAGE = Path(__file__).parent / "static" / "index.html"


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(PAGE)


def _change(change_id):
    change = changes.find(change_id)
    if change is None:
        raise HTTPException(404, "no such change")
    return change


@app.get("/api/changes")
def list_changes():
    return [changes.summary(c) for c in changes.CHANGES]


@app.get("/api/changes/{change_id}")
def get_change(change_id: str):
    change = _change(change_id)
    return changes.summary(change) | {"diff": changes.diff(change)}


@app.post("/api/changes/{change_id}/verify")
def run_checks(change_id: str):
    return changes.verify(_change(change_id))


@app.get("/api/replay")
def replay(golden: bool = True, scan: bool = True, over_lines: int = Query(150, ge=0, le=1000), untested: bool = True):
    return policy.compare(golden, scan, over_lines, untested)
