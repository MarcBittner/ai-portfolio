"""Serves the page, the recorded answers and the recorded sounds. Nothing is computed by a model here."""

import json
import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from songmatch.judge import grid, verdict

ROOT = Path(__file__).resolve().parents[2]
DATA = Path(os.environ.get("DATA_DIR", ROOT / "data"))
WEB = Path(os.environ.get("WEB_DIR", ROOT / "web"))
METHODS = ("fp", "net")

RESULT = json.loads((DATA / "results.json").read_text())
CLIPS = {(c["piece"], c["speed"], c["key"]): c for c in RESULT["clips"]}


def _summary() -> dict:
    cells = {m: grid(RESULT["clips"], m, RESULT["bars"][m]) for m in METHODS}
    rows = [
        {"speed": speed, "key": key, "tried": tried, **{m: cells[m][(speed, key)][0] for m in METHODS}}
        for (speed, key), (_, tried) in cells["fp"].items()
    ]
    pieces = [{k: p[k] for k in ("number", "sound", "bpm")} for p in RESULT["pieces"]]
    return {"pieces": pieces, "speeds": RESULT["speeds"], "keys": RESULT["keys"], "grid": rows}


SUMMARY = _summary()
app = FastAPI(title="Sped-up song matcher")


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/start")
def start() -> dict:
    return SUMMARY


@app.get("/api/ask")
def ask(piece: int, speed: int, key: int) -> dict:
    clip = CLIPS.get((piece, speed, key))
    if clip is None:
        raise HTTPException(422, "No recording for that tune, speed and key.")
    answer = {}
    for method in METHODS:
        bar = RESULT["bars"][method]
        said = verdict(clip[method], piece, bar)
        named = None if said == "none" else clip[method]["named"]
        answer[method] = {"verdict": said, "named": named, "score": clip[method]["score"], "bar": bar}
    return answer


@app.get("/api/sound/{piece}/{speed}/{key}")
def sound(piece: int, speed: int, key: int) -> Response:
    clip = CLIPS.get((piece, speed, key))
    if clip is None:
        raise HTTPException(404, "No recording for that tune, speed and key.")
    with open(DATA / "sounds" / f"{piece:02d}.pack", "rb") as pack:
        pack.seek(clip["at"])
        data = pack.read(clip["bytes"])
    return Response(data, media_type="audio/mpeg", headers={"Cache-Control": "public, max-age=3600"})


@app.get("/")
def page() -> FileResponse:
    return FileResponse(WEB / "index.html")


app.mount("/static", StaticFiles(directory=WEB), name="static")
