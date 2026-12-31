import secrets
import threading
from collections import OrderedDict
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from gatedesk import gates
from gatedesk.faults import FAULTS
from gatedesk.paper import release_paper

STATIC = Path(__file__).with_name("static")
KEEP = 200
app = FastAPI(title="Release gates for a river gauge sandbox", docs_url=None, redoc_url=None)
RUNS: "OrderedDict[str, dict]" = OrderedDict()
LOCK = threading.Lock()
SLOTS = threading.Semaphore(2)

SHOWN = ["pipelines/.gitlab-ci.yml", "pipelines/github-actions-release.yml", "infra/main.tf", "infra/variables.tf",
         "src/gatedesk/gates.py", "sample/Dockerfile", "sample/requirements.txt", "sample/lambda_handler.py",
         "sample/hydro/feed.py", "sample/hydro/store.py", "sample/tests/test_hydro.py", "reports/terraform-scan.txt",
         "reports/container-current.txt", "reports/container-old.json"]


class RunRequest(BaseModel):
    faults: list[str] = Field(default_factory=list, max_length=len(FAULTS))
    repaired: list[str] = Field(default_factory=list, max_length=len(FAULTS))
    previous: str | None = Field(default=None, max_length=40)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def page():
    return FileResponse(STATIC / "index.html")


@app.get("/api/catalog")
def catalog():
    return {"faults": [{"id": k, "title": v["title"], "repair": v["repair_title"]} for k, v in FAULTS.items()],
            "files": SHOWN}


@app.get("/api/file", response_class=PlainTextResponse)
def show_file(name: str):
    if name not in SHOWN:
        raise HTTPException(404, {"field": "name", "message": "not one of the files shown here"})
    return (gates.PROJECT / name).read_text()


@app.post("/api/run")
def start(request: RunRequest):
    for field in ("faults", "repaired"):
        unknown = [v for v in getattr(request, field) if v not in FAULTS]
        if unknown:
            raise HTTPException(422, {"field": field, "message": "unknown fault: " + unknown[0][:40]})
    if not SLOTS.acquire(timeout=20):
        raise HTTPException(503, {"field": "faults", "message": "other runs are using the gates, try again"})
    try:
        run = gates.release_run(request.faults, request.repaired)
    finally:
        SLOTS.release()
    run.update(id=secrets.token_hex(8), at=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
               faults=request.faults, repaired=request.repaired, previous=request.previous)
    with LOCK:
        RUNS[run["id"]] = run
        while len(RUNS) > KEEP:
            RUNS.popitem(last=False)
    return run


def stored(run_id: str) -> dict:
    with LOCK:
        run = RUNS.get(run_id)
    if not run:
        raise HTTPException(404, {"field": "run_id", "message": "that run is gone; run the gates again"})
    return run


@app.get("/api/run/{run_id}/paper.md")
def paper(run_id: str):
    run = stored(run_id)
    if not run["passed"]:
        raise HTTPException(409, {"field": "run_id", "message": "a stopped release gets no paper"})
    with LOCK:
        earlier = RUNS.get(run["previous"] or "")
    if earlier and earlier["passed"]:
        earlier = None
    return PlainTextResponse(release_paper(run, earlier), media_type="text/markdown", headers={
        "Content-Disposition": f'attachment; filename="release-paper-{run_id}.md"'})
