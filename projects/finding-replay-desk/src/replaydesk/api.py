from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse

from . import core, data

app = FastAPI(title="finding-replay-desk")
PAGE = Path(__file__).parent / "static" / "index.html"


@app.get("/")
def page():
    return FileResponse(PAGE)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/board")
def board(fixed: Annotated[list[str] | None, Query()] = None):
    return core.board(fixed or ())


@app.get("/api/findings/{key}/ticket")
def ticket(key: str, fixed: bool = False):
    if key not in core.FINDINGS:
        raise HTTPException(404, "unknown finding")
    return core.ticket(key, fixed)


@app.get("/api/log")
def log():
    hits = {line: [k for k in core.FINDINGS if line in core.log_hits(k)] for line in data.ACCESS_LOG}
    return [{"line": line, "matches": keys} for line, keys in hits.items()]
