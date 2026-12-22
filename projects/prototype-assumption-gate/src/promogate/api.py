import threading
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from promogate import gate

app = FastAPI(title="prototype-assumption-gate")
STATIC = Path(__file__).parent / "static"
_records: list[dict] = []
_lock = threading.Lock()


class Promotion(BaseModel):
    capability: str = Field(max_length=40)
    version: str = Field(max_length=40)


def _evaluate(cap_id: str, version_id: str) -> dict:
    try:
        return gate.evaluate(cap_id, version_id)
    except KeyError as exc:
        raise HTTPException(404, "unknown capability or version") from exc


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/board")
def board():
    promoted = {r["capability"]: r["version"] for r in _records}
    return [
        {
            "id": c.id,
            "title": c.title,
            "question": c.question,
            "squad": c.squad,
            "milestone": c.milestone,
            "decision": c.decision,
            "promoted": promoted.get(c.id),
            "versions": [
                {"id": v.id, "label": v.label, "change": v.change, **gate.evaluate(c.id, v.id)}
                for v in c.versions
            ],
        }
        for c in gate.CAPABILITIES
    ]


@app.post("/api/promote")
def promote(body: Promotion):
    result = _evaluate(body.capability, body.version)
    if body.version == "prototype":
        raise HTTPException(409, {"reason": "A prototype is the reference, not a release.", "failed": []})
    if result["failed"]:
        raise HTTPException(409, {"reason": "Researcher's assumptions not met.", "failed": result["failed"]})
    record = {"capability": body.capability, "version": body.version, **result["provenance"]}
    with _lock:
        _records[:] = [r for r in _records if r["capability"] != body.capability]
        _records.append(record)
    return record


@app.get("/api/records")
def records():
    return _records


@app.post("/api/reset")
def reset():
    with _lock:
        _records.clear()
    return {"ok": True}
