import threading
from datetime import date
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel

from . import data, pipeline

app = FastAPI(title="Premium and claims load check")
STATIC = Path(__file__).parent / "static"
LOCK = threading.Lock()
START = data.MONTHS[:2]
state: dict = {"months": list(START), "corrections": {}}


class Correction(BaseModel):
    line_id: str
    values: dict[str, str]


def snapshot() -> dict:
    db = pipeline.build(state["months"], state["corrections"])
    recon = pipeline.reconciliation(db, state["months"])
    held = pipeline.held_rows(db)
    result = {
        "months": state["months"],
        "next_month": next((m for m in data.MONTHS if m not in state["months"]), None),
        "as_of": data.month_end(state["months"][-1]).isoformat(),
        "reconciliation": recon,
        "held": held,
        "report": pipeline.report(db),
        "measures": [
            {"name": n, "dax": d, "column": pipeline.MEASURE_COLUMNS[n]} for n, d in pipeline.measures().items()
        ],
        "sql": {n: (pipeline.SQL / f"{n}.sql").read_text() for n in ("bronze_silver", "gold", "report")},
        "corrected": len(state["corrections"]),
    }
    db.close()
    return result


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/api/state")
def get_state() -> dict:
    with LOCK:
        return snapshot()


@app.post("/api/load-next")
def load_next() -> dict:
    with LOCK:
        month = next((m for m in data.MONTHS if m not in state["months"]), None)
        if month is None:
            raise HTTPException(409, "Every file is already loaded. Press Reset sample data to start again.")
        state["months"].append(month)
        return snapshot()


@app.post("/api/correct")
def correct(c: Correction) -> dict:
    with LOCK:
        db = pipeline.build(state["months"], state["corrections"])
        row = next((h for h in pipeline.held_rows(db) if h["line_id"] == c.line_id), None)
        db.close()
        if row is None:
            raise HTTPException(409, "That row is no longer held.")
        allowed = list(row["values"])
        if not allowed:
            raise HTTPException(409, "This is a repeat of a row that is already loaded. There is nothing to correct.")
        if not c.values or set(c.values) - set(allowed):
            raise HTTPException(422, f"Only these fields can be changed: {', '.join(allowed)}")
        for name, value in c.values.items():
            value = value.strip()
            try:
                if name.endswith("_date"):
                    date.fromisoformat(value)
                elif name != "policy_number":
                    float(value.replace(",", ""))
                elif not value:
                    raise ValueError
            except ValueError:
                raise HTTPException(422, f"'{value}' is not a valid {name.replace('_', ' ')}.") from None
            c.values[name] = value
        state["corrections"].setdefault(c.line_id, {}).update(c.values)
        return snapshot()


@app.post("/api/reset")
def reset() -> dict:
    with LOCK:
        state["months"] = list(START)
        state["corrections"] = {}
        return snapshot()


@app.get("/files/{month}/{kind}.csv", response_class=PlainTextResponse)
def source_file(month: str, kind: str) -> str:
    if month not in data.MONTHS or kind not in ("premium", "claims"):
        raise HTTPException(404, "No such file.")
    return data.as_csv(month, kind)


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
