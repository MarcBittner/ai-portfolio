import os
from pathlib import Path
from typing import Literal

from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import check, count
from .paths import ROOT

PAGE = Path(__file__).with_name("static") / "index.html"


class Ask(BaseModel):
    step: Literal["today", "tested", "comment", "number"]


def create_app(built=None):
    built = Path(built or os.environ.get("BUILT") or ROOT / "built")
    app = FastAPI(title="Which tests still count", docs_url=None, redoc_url=None, openapi_url=None)

    @app.get("/health")
    def health():
        return {"ok": (built / "records" / "today.json").exists()}

    @app.get("/")
    def page():
        return FileResponse(PAGE)

    @app.post("/api/check")
    def run_check(ask: Ask):
        decision = check.step(built, ask.step)
        keep = ("answer", "points", "requirements", "changed_functions", "total", "to_run", "green")
        return {key: decision[key] for key in keep}

    @app.get("/api/count")
    def practice():
        return count.count(built)

    return app
