import os
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, PlainTextResponse

from . import mapping, pipeline, sources

WEB = Path(os.environ.get("WEB_DIR") or Path(__file__).resolve().parents[2] / "web")
app = FastAPI(title="ERP load reconciliation desk")


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(WEB / "index.html")


@app.get("/api/setup")
def setup():
    return {"nights": sources.NIGHTS,
            "rules": [{"id": k, "title": t, "why": w} for k, (t, w) in mapping.RULES.items()],
            "mapping": mapping.MAPPING, "sql": pipeline.sql_files()}


@app.get("/api/run/{night}")
def run(night: str, rule: Annotated[list[str] | None, Query()] = None):
    try:
        return pipeline.run(night, rule or [])
    except KeyError:
        raise HTTPException(404, "no such night") from None


@app.get("/api/source/{night}", response_class=PlainTextResponse)
def source(night: str):
    if night not in {n["id"] for n in sources.NIGHTS}:
        raise HTTPException(404, "no such night")
    return sources.erp_csv(night)


@app.get("/mapping.md", response_class=PlainTextResponse)
def mapping_md():
    return mapping.markdown()
