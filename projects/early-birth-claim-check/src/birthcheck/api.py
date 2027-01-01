"""The page and its two requests. Nothing a visitor sends is kept."""

import json
import os
from pathlib import Path
from typing import Literal

from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel

PAGE = Path(__file__).parent / "static" / "index.html"
RESULTS = Path(os.environ.get("BIRTHCHECK_RESULTS", Path(__file__).parent / "results.json"))


def create_app(results: Path = RESULTS) -> FastAPI:
    data = json.loads(results.read_text())
    app = FastAPI(title="Early birth claim check")

    class Choice(BaseModel):
        member_from: Literal["signup", "first_talk", "third_talk"]

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.get("/")
    def page():
        return FileResponse(PAGE)

    @app.get("/api/start")
    def start():
        return {"default": data["default"], "fee": data["fee"], "claims": data["claims"]}

    @app.post("/api/check")
    def check(choice: Choice):
        return data["results"][choice.member_from]

    return app
