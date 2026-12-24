import asyncio
import os
import time
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Annotated

import httpx
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, field_validator

from . import revise

WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "out")).resolve()
TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript", ".mjs": "text/javascript", ".css": "text/css",
         ".wasm": "application/wasm", ".woff2": "font/woff2", ".txt": "text/plain; charset=utf-8"}
MAX_BODY = 120_000
MODEL_SECONDS = 60

app = FastAPI(title="Agent change replay bench", docs_url=None, redoc_url=None, openapi_url=None)
model_slots = asyncio.Semaphore(3)
model_calls: list[float] = []


class Change(BaseModel):
    files: dict[str, str]
    brief: str = Field(min_length=1, max_length=20_000)

    @field_validator("files")
    @classmethod
    def known_files(cls, files: dict[str, str]) -> dict[str, str]:
        missing = [path for path in revise.EDITABLE if path not in files]
        if missing:
            raise ValueError(f"missing {', '.join(missing)}")
        if any(len(files[path]) > revise.MAX_CHARS for path in revise.EDITABLE):
            raise ValueError(f"a file is longer than {revise.MAX_CHARS} characters")
        return files


def small_body(request: Request) -> None:
    size = request.headers.get("content-length", "")
    if not size.isdigit() or int(size) > MAX_BODY:
        raise HTTPException(413, "The change is too large to send.")


async def http_client() -> AsyncIterator[httpx.AsyncClient]:
    async with httpx.AsyncClient(timeout=MODEL_SECONDS) as client:
        yield client


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "model": bool(os.environ.get("LLM_GATEWAY_URL"))}


@app.post("/api/revise", dependencies=[Depends(small_body)])
async def next_round(change: Change, client: Annotated[httpx.AsyncClient, Depends(http_client)]) -> dict:
    if not os.environ.get("LLM_GATEWAY_URL"):
        raise HTTPException(409, "No model is connected.")
    now = time.monotonic()
    model_calls[:] = [t for t in model_calls if now - t < 3600]
    if len(model_calls) >= int(os.environ.get("MODEL_HOUR_CAP", "60")) or model_slots.locked():
        raise HTTPException(409, "The model is busy with other visitors.")
    model_calls.append(now)
    async with model_slots:
        try:
            text, source = await revise.ask_model(change.files, change.brief, client)
            return {"files": revise.read_reply(text, change.files), "source": source}
        except revise.NoAnswer as e:
            raise HTTPException(424, str(e)) from e
        except revise.Refused as e:
            raise HTTPException(422, str(e)) from e


@app.get("/{path:path}")
def web(path: str, request: Request) -> FileResponse:
    file = (WEB / (path or "index.html")).resolve()
    if not file.is_relative_to(WEB) or not file.is_file() or file.suffix == ".gz":
        raise HTTPException(404, "Not found")
    headers = {"cache-control": "public, max-age=31536000, immutable" if path.startswith("_next/static/")
               else "public, max-age=86400" if path.startswith("php/") else "no-cache",
               "vary": "accept-encoding", "x-content-type-options": "nosniff"}
    media_type = TYPES.get(file.suffix, "application/octet-stream")
    packed = file.with_name(file.name + ".gz")
    if packed.is_file() and "gzip" in request.headers.get("accept-encoding", ""):
        return FileResponse(packed, media_type=media_type, headers={**headers, "content-encoding": "gzip"})
    return FileResponse(file, media_type=media_type, headers=headers)
