import csv
import io
from datetime import date
from math import isfinite
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from .data import ASSETS, RECORDS
from .engine import AS_OF, METHODS, SEALED, THEMES, evaluate, seal

app = FastAPI(title="Field evidence check", docs_url=None, redoc_url=None)
INDEX = Path(__file__).parent / "static" / "index.html"
MAX_ROWS = 300


class Evaluate(BaseModel):
    theme: str
    records: list[dict] = Field(max_length=MAX_ROWS)


class Csv(BaseModel):
    theme: str
    text: str = Field(max_length=20000)


def theme_of(name):
    if name not in THEMES:
        raise HTTPException(422, f"theme: must be one of {', '.join(THEMES)}")
    return THEMES[name]


def clean(theme, row, where):
    facts = [r["fact"] for r in theme_of(theme)["rules"]]
    ids = [a["id"] for a in ASSETS[theme]]
    out = {}
    for key, allowed in (("asset", ids), ("fact", facts), ("method", list(METHODS))):
        value = str(row.get(key) or "").strip()
        if value not in allowed:
            raise HTTPException(422, f"{where} {key}: must be one of {', '.join(allowed)}")
        out[key] = value
    for key in ("value", "distance_m"):
        try:
            number = float(row.get(key))
        except (TypeError, ValueError):
            number = -1.0
        if not isfinite(number) or not 0 <= number <= 1e6:
            raise HTTPException(422, f"{where} {key}: must be a number from 0 to 1000000")
        out[key] = number
    try:
        day = date.fromisoformat(str(row.get("captured") or "").strip())
    except ValueError:
        raise HTTPException(422, f"{where} captured: must be a date as YYYY-MM-DD") from None
    if day > AS_OF:
        raise HTTPException(422, f"{where} captured: cannot be after {AS_OF}")
    out["captured"] = day.isoformat()
    return out


@app.get("/")
def index():
    return FileResponse(INDEX)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/start")
def start():
    return {"as_of": AS_OF.isoformat(), "themes": THEMES, "methods": METHODS, "assets": ASSETS, "records": RECORDS}


@app.post("/api/evaluate")
def run(body: Evaluate):
    theme_of(body.theme)
    records = [{**clean(body.theme, r, f"record {i}"), "seal": str(r.get("seal") or "")}
               for i, r in enumerate(body.records, 1)]
    return evaluate(body.theme, ASSETS[body.theme], records)


@app.post("/api/import")
def import_csv(body: Csv):
    theme_of(body.theme)
    reader = csv.DictReader(io.StringIO(body.text.strip()), skipinitialspace=True)
    missing = [k for k in SEALED if k not in (reader.fieldnames or [])]
    if missing:
        raise HTTPException(422, f"header: missing column {', '.join(missing)}")
    rows = []
    for i, row in enumerate(reader, 2):
        if len(rows) >= MAX_ROWS:
            raise HTTPException(422, f"rows: at most {MAX_ROWS}")
        out = clean(body.theme, row, f"line {i}")
        rows.append({**out, "seal": seal(out)})
    if not rows:
        raise HTTPException(422, "rows: add at least one line under the header")
    return {"records": rows}
