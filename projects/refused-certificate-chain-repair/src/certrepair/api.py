import json
import os
import tempfile
import threading
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, ConfigDict, Field, StrictBool, ValidationError
from starlette.concurrency import run_in_threadpool

from .check import MAX_TEXT, Refused, check_pasted, check_sample
from .make_sets import SAMPLES, make_sets

STATIC = Path(__file__).parent / "static"
MAX_BODY = 200_000


class Check(BaseModel):
    model_config = ConfigDict(extra="forbid")
    sample: str | None = Field(None, max_length=40)
    pem: str | None = Field(None, max_length=MAX_TEXT)
    hostname: str = Field("", max_length=253)
    repaired: StrictBool = False
    trust_root: StrictBool = False


def _no(status: int, why: str) -> JSONResponse:
    return JSONResponse({"detail": why}, status_code=status)


def _sets_dir() -> Path:
    built = os.environ.get("CERT_SETS")
    if built:
        return Path(built)
    out = Path(tempfile.mkdtemp(prefix="certsets-"))
    make_sets(out)
    return out


def create_app(sets: Path | None = None) -> FastAPI:
    sets = sets or _sets_dir()
    app = FastAPI(title="Refused certificate chain repair", docs_url=None, redoc_url=None,
                  openapi_url=None)
    slots = threading.Semaphore(4)

    def run(asked: Check) -> dict:
        with slots:
            if asked.pem is None:
                return check_sample(sets, asked.sample, asked.repaired)
            return check_pasted(asked.pem, asked.hostname, asked.trust_root)

    @app.get("/health")
    def health():
        return {"status": "ok", "samples": len(SAMPLES)}

    @app.get("/api/example")
    def example():
        folder = sets / "expired" / "fixed"
        pem = "".join((folder / f"{n}.pem").read_text()
                      for n in ("server", "intermediate", "root"))
        return {"pem": pem, "hostname": SAMPLES["expired"]}

    @app.get("/")
    def page():
        return FileResponse(STATIC / "index.html")

    @app.post("/api/check")
    async def check(request: Request):
        body = bytearray()
        async for part in request.stream():
            body += part
            if len(body) > MAX_BODY:
                return _no(413, "That is too much text. Paste only the certificates.")
        if b"private key" in body.lower():
            return _no(422, "This text holds a private key. It was refused before anything was parsed or stored.")
        try:
            # Validated by hand: the framework's own error answer repeats what was sent.
            asked = Check.model_validate(json.loads(bytes(body)))
        except (ValueError, ValidationError, RecursionError):
            return _no(422, "The request was not understood, or a field is too long.")
        if (asked.pem is None) == (asked.sample is None):
            return _no(422, "Send one sample or pasted certificates, not both.")
        try:
            return await run_in_threadpool(run, asked)
        except Refused as why:
            return _no(422, str(why))

    return app
