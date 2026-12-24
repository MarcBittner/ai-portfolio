import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from . import note

app = FastAPI(title="Cross-team failure drill")
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/api/note")
async def write_note(facts: note.Facts) -> dict:
    return await note.write(facts)


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True))
