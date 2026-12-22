import os
from datetime import date
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import db, note, rules

app = FastAPI(title="Prescription history check desk")
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
HEADERS = {"Content-Security-Policy": "default-src 'self'; style-src 'self' 'unsafe-inline'",
           "X-Content-Type-Options": "nosniff", "X-Frame-Options": "DENY", "Referrer-Policy": "no-referrer"}


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    if not request.url.path.startswith(("/docs", "/openapi")):
        response.headers.update(HEADERS)
    if request.url.path.startswith("/api"):
        response.headers["Cache-Control"] = "no-store"
    return response


class DraftRequest(BaseModel):
    plant_error: bool = False


class Sentence(BaseModel):
    text: str = Field(min_length=1, max_length=400)
    cites: list[str] = Field(max_length=20)


class Decision(BaseModel):
    action: Literal["released", "held"]
    reason: str = Field(default="", max_length=300)
    note: list[Sentence] = Field(default_factory=list, max_length=13)


def load(c, rx_id: int, lock: bool = False) -> dict:
    rx = c.execute("SELECT r.*, r.strength_mg::float AS strength_mg, p.name AS patient, p.born "
                   "FROM prescriptions r JOIN patients p ON p.id = r.patient_id WHERE r.id = %s"
                   + (" FOR UPDATE OF r" if lock else ""), (rx_id,)).fetchone()
    if not rx:
        raise HTTPException(404, "No such prescription")
    fills = c.execute("SELECT *, strength_mg::float AS strength_mg FROM fills WHERE patient_id = %s "
                      "ORDER BY filled DESC, id", (rx["patient_id"],)).fetchall()
    trail = c.execute("SELECT at, action, detail FROM audit WHERE prescription_id = %s ORDER BY id",
                      (rx_id,)).fetchall()
    return {"rx": rx, "fills": fills, "audit": trail, "check": rules.check(rx, fills, date.today())}


def log(c, rx_id: int, action: str, detail: str) -> None:
    c.execute("INSERT INTO audit (prescription_id, action, detail) VALUES (%s,%s,%s)", (rx_id, action, detail))


@app.get("/health")
def health() -> dict:
    with db.connect() as c:
        c.execute("SELECT 1 FROM prescriptions LIMIT 1")
    return {"status": "ok", "database": "postgresql"}


@app.get("/api/queue")
def queue() -> list[dict]:
    with db.connect() as c:
        ids = [r["id"] for r in c.execute("SELECT id FROM prescriptions ORDER BY id").fetchall()]
        items = [load(c, i) for i in ids]
    rank = {"high": 0, "review": 1, "clear": 2}
    items.sort(key=lambda d: (d["rx"]["status"] != "waiting", rank[d["check"]["status"]], d["rx"]["id"]))
    return [{"id": d["rx"]["id"], "patient": d["rx"]["patient"], "drug": d["rx"]["drug"],
             "strength_mg": d["rx"]["strength_mg"], "status": d["rx"]["status"], "check": d["check"]["status"],
             "findings": len(d["check"]["findings"])} for d in items]


@app.get("/api/prescriptions/{rx_id}")
def prescription(rx_id: int) -> dict:
    with db.connect() as c:
        return load(c, rx_id)


@app.post("/api/prescriptions/{rx_id}/draft")
def draft(rx_id: int, body: DraftRequest) -> dict:
    with db.connect() as c:
        d = load(c, rx_id)
    data = note.facts(d["rx"], d["fills"], d["check"])
    sentences, source = note.draft(data)
    if body.plant_error:
        sentences = [*sentences, {"text": note.PLANTED, "cites": ["RX"]}]
    return {"source": source, "sent": data, "sentences": note.verify(sentences, data)}


@app.post("/api/prescriptions/{rx_id}/decision")
def decide(rx_id: int, body: Decision) -> dict:
    with db.connect() as c:
        d = load(c, rx_id, lock=True)
        if d["rx"]["status"] != "waiting":
            raise HTTPException(409, f"This prescription was already {d['rx']['status']}")
        reason = body.reason.strip()
        needs_reason = body.action == "held" or d["check"]["status"] == "high"
        if needs_reason and len(reason) < 15:
            raise HTTPException(422, "Write a reason of at least 15 characters")
        checked = note.verify([s.model_dump() for s in body.note],
                              note.facts(d["rx"], d["fills"], d["check"]))
        refused = next((s for s in checked if not s["ok"]), None)
        if refused:
            raise HTTPException(422, f"The note has an unsupported sentence. {refused['problem']}")
        c.execute("UPDATE prescriptions SET status = %s WHERE id = %s", (body.action, rx_id))
        log(c, rx_id, body.action, reason or "No reason required")
        if checked:
            log(c, rx_id, "note saved", " ".join(s["text"] for s in checked))
        return load(c, rx_id)


@app.post("/api/reset")
def reset() -> dict:
    db.reset()
    return {"status": "reset"}


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
