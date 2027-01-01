"""Serves the recorded measurements and the ten recordings. No model runs here."""

import json
import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .verdict import NAMES, WAYS, judge

ROOT = Path(__file__).resolve().parents[2]
SPEAKERS = (1, 2, 4, 8)
LIMIT_MIN_MS, LIMIT_MAX_MS = 300, 5000


def create_app(results=None, web=None):
    results = Path(results or os.environ.get("RESULTS_FILE") or ROOT / "results" / "measurements.json")
    web = Path(web or os.environ.get("WEB_DIR") or ROOT / "web")
    data = json.loads(results.read_text()) if results.exists() else None
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    def measured():
        if data is None:
            raise HTTPException(409, "Nothing has been measured yet. Run python measure.py, then start again.")
        return data

    @app.get("/health")
    def health():
        return {"ok": True, "measured": data is not None}

    @app.get("/api/verdict")
    def verdict(speakers: int = Query(...), limit_ms: int = Query(..., ge=LIMIT_MIN_MS, le=LIMIT_MAX_MS)):
        d = measured()
        if speakers not in SPEAKERS:
            raise HTTPException(422, "speakers must be 1, 2, 4 or 8")
        listen = []
        for clip in d["listen"]:
            lines = []
            for way in WAYS:
                words = clip["heard"][way][str(speakers)]
                same = next((line for line in lines if line["words"] == words), None)
                if same:
                    same["ways"].append(NAMES[way])
                else:
                    lines.append({"ways": [NAMES[way]], "words": words})
            listen.append({"file": clip["file"], "seconds": clip["seconds"], "said": clip["said"], "lines": lines})
        return {**judge(d, speakers, limit_ms), "listen": listen}

    @app.get("/api/about")
    def about():
        d = measured()
        keep = ("measured_at", "minutes", "machine", "versions", "model", "sizes_mb", "spread_ms", "rounds",
                "warmup_moments", "ref_words", "texts_changed_between_rounds")
        speech = {k: v for k, v in d["speech"].items() if k != "ids"}
        return {**{k: d[k] for k in keep}, "speech": speech}

    @app.get("/")
    def index():
        return FileResponse(web / "index.html")

    app.mount("/", StaticFiles(directory=web), name="web")
    return app
