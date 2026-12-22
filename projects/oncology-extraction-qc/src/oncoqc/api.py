from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse, Response
from pydantic import BaseModel

from .extractor import VERSIONS
from .qc import DECISIONS, Desk
from .synth import BATCHES, PER_BATCH

app = FastAPI(title="Oncology extraction quality control")
desk = Desk()
STATIC = Path(__file__).parent / "static"

Version = Query("current", pattern="^(current|candidate)$")
Batch = Query(BATCHES[-1], pattern=r"^2026-(0[7-9]|1[0-2])$")


class Decision(BaseModel):
    id: int
    decision: str


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/meta")
def meta():
    return {"batches": BATCHES, "versions": VERSIONS, "decisions": DECISIONS, "per_batch": PER_BATCH}


@app.get("/api/overview")
def overview(version: str = Version, batch: str = Batch):
    return {
        "gate": desk.gate(version, batch),
        "metrics": desk.metrics(version, [batch]),
        "discrepancies": desk.discrepancies(version, batch),
        "drift": desk.drift(version),
    }


@app.get("/api/source/{value_id}")
def source(value_id: int):
    found = desk.source(value_id)
    if not found:
        raise HTTPException(404, "No such value")
    return found


@app.post("/api/decide")
def decide(body: Decision):
    if body.decision not in DECISIONS:
        raise HTTPException(422, "Unknown decision")
    if not desk.decide(body.id, body.decision):
        raise HTTPException(404, "No open discrepancy with that id")
    return {"ok": True}


@app.post("/api/withhold-open")
def withhold_open(version: str = Version, batch: str = Batch):
    return {"withheld": desk.withhold_open(version, batch)}


@app.post("/api/reset")
def reset():
    desk.reset()
    return {"ok": True}


@app.get("/api/compare")
def compare():
    return desk.compare()


@app.get("/api/report")
def report(version: str = Version, batch: str = Batch):
    return PlainTextResponse(desk.report(version, batch))


def _released_or_409(version: str, batch: str) -> None:
    if desk.gate(version, batch)["status"] == "HOLD":
        raise HTTPException(409, "Batch is on hold: review or withhold the open critical discrepancies first")


@app.get("/api/export.csv")
def export_csv(version: str = Version, batch: str = Batch):
    _released_or_409(version, batch)
    return Response(
        desk.csv(version, batch),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="extract-{batch}.csv"'},
    )


@app.get("/api/export.fhir.json")
def export_fhir(version: str = Version, batch: str = Batch):
    _released_or_409(version, batch)
    return JSONResponse(desk.fhir(version, batch), media_type="application/fhir+json")
