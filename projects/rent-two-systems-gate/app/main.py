import json
from pathlib import Path

from fastapi import FastAPI, Query
from fastapi.responses import FileResponse

from .tie import tie

HERE = Path(__file__).parent
NOTES_FILE = HERE / "notes.json"
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)


def notes():
    try:
        return json.loads(NOTES_FILE.read_text())
    except (OSError, ValueError):
        return {}


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/tie")
def api_tie(fix: list[str] = Query(default=[], max_length=8)):
    return {**tie(fix), "notes": notes()}


@app.get("/")
def index():
    return FileResponse(HERE / "static" / "index.html", headers={"Cache-Control": "no-cache"})
