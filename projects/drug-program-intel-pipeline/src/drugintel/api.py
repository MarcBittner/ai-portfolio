import os
import threading
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles

from . import db, pipeline, report, sample
from .vocab import PHASES

app = FastAPI(title="Drug program intelligence pipeline")
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
BUSY = threading.Lock()


def project_or_404(key: str) -> dict:
    found = next((p for p in sample.PROJECTS if p["key"] == key), None)
    if not found:
        raise HTTPException(404, "No such project")
    return found


@app.get("/health")
def health() -> dict:
    with db.connect() as c:
        c.execute("SELECT 1 FROM programs LIMIT 1")
    return {"status": "ok", "database": "postgresql"}


@app.get("/api/state")
def state() -> dict:
    with db.connect() as c:
        programs = pipeline.published(c)
        runs = c.execute("SELECT * FROM runs ORDER BY id DESC LIMIT 5").fetchall()
        rejected = c.execute("""SELECT d.title, d.source_type, e.note FROM extractions e
                                JOIN documents d ON d.id = e.document_id WHERE e.record IS NULL ORDER BY d.id""")
        return {"projects": sample.PROJECTS, "phases": PHASES, "programs": programs, "runs": runs,
                "set_aside": rejected.fetchall()}


@app.get("/api/programs/{program_id}/sources")
def sources(program_id: int) -> list[dict]:
    with db.connect() as c:
        program = c.execute("SELECT documents FROM programs WHERE id = %s", (program_id,)).fetchone()
        if not program:
            raise HTTPException(404, "No such program")
        return c.execute("""SELECT d.id, d.source_type, d.published, d.title, d.body, e.reader, e.note, e.record
                            FROM documents d JOIN extractions e ON e.document_id = d.id
                            WHERE d.id = ANY(%s) ORDER BY d.published DESC""", (program["documents"],)).fetchall()


@app.post("/api/runs/{batch}", status_code=202)
def start_run(batch: str) -> dict:
    if batch not in sample.BATCHES:
        raise HTTPException(404, "No such feed")
    if not BUSY.acquire(blocking=False):
        raise HTTPException(409, "A run is already in progress. Wait for it to finish.")
    try:
        run_id = pipeline.start(batch)
    except Exception:
        BUSY.release()
        raise

    def work() -> None:
        try:
            pipeline.execute(run_id, batch, pipeline.default_chat())
        finally:
            BUSY.release()

    threading.Thread(target=work, daemon=True).start()
    return {"run_id": run_id}


@app.post("/api/projects/{key}/briefing")
def briefing(key: str) -> dict:
    project = project_or_404(key)
    with db.connect() as c:
        every = pipeline.published(c)
    rows = [p for p in every if p["indication"] == project["indication"]]
    chat = report.gateway if os.environ.get("LLM_GATEWAY_URL") else None
    return report.briefing(project["question"], rows, every, chat)


@app.post("/api/reset")
def reset() -> dict:
    if not BUSY.acquire(blocking=False):
        raise HTTPException(409, "A run is already in progress. Wait for it to finish.")
    try:
        pipeline.reset()
    finally:
        BUSY.release()
    return {"status": "reset"}


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
