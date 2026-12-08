from __future__ import annotations

import asyncio
import os
from pathlib import Path

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import evaluate, llm
from .audit import verify
from .data import CASE_BY_ID, CASES, GUIDED, POLICY
from .operator import run

app = FastAPI(title="operator-run-console")
STATIC = Path(os.environ.get("STATIC_DIR", Path(__file__).parent / "static"))
PACE = float(os.environ.get("PACE", "0.45"))


def public_case(c: dict) -> dict:
    return {k: c[k] for k in ("id", "customer", "merchant", "amount", "reason", "message")} | {
        "guided": c["id"] in GUIDED}


@app.get("/health")
def health() -> dict:
    return {"ok": True, "gateway": llm.configured()}


@app.get("/api/cases")
def cases() -> list[dict]:
    return [public_case(c) for c in CASES]


@app.get("/api/policy")
def policy() -> list[dict]:
    return [{"id": i, "title": t, "text": x} for i, t, x in POLICY]


@app.get("/api/eval")
def eval_table() -> dict:
    return evaluate.report()


@app.post("/api/verify")
def verify_chain(entries: list[dict]) -> JSONResponse:
    try:
        ok, bad = verify(entries)
    except (KeyError, TypeError):
        return JSONResponse({"ok": False, "first_bad": 0}, status_code=422)
    return JSONResponse({"ok": ok, "first_bad": bad})


@app.websocket("/ws/run")
async def ws_run(ws: WebSocket) -> None:
    await ws.accept()
    visitor = ws.headers.get("x-forwarded-for", ws.client.host if ws.client else "").split(",")[0]
    try:
        while True:
            msg = await ws.receive_json()
            case_id = msg.get("case_id")
            if case_id not in CASE_BY_ID:
                await ws.send_json({"type": "error", "detail": "unknown case"})
                continue
            decisions: asyncio.Queue[str] = asyncio.Queue()

            async def ask(_verdict: dict, q: asyncio.Queue[str] = decisions) -> str:
                return await q.get()

            async def pump(cid: str = case_id, q: asyncio.Queue[str] = decisions) -> None:
                async for ev in run(cid, ask, visitor=visitor, pace=PACE):
                    await ws.send_json(ev)

            task = asyncio.create_task(pump())
            while not task.done():
                recv = asyncio.create_task(ws.receive_json())
                await asyncio.wait({task, recv}, return_when=asyncio.FIRST_COMPLETED)
                if recv.done():
                    m = recv.result()
                    if m.get("decision") in ("approve", "reject"):
                        decisions.put_nowait(m["decision"])
                else:
                    recv.cancel()
            task.result()
    except WebSocketDisconnect:
        return


if STATIC.is_dir():
    app.mount("/assets", StaticFiles(directory=STATIC / "assets"), name="assets")

    @app.get("/")
    def index() -> FileResponse:
        return FileResponse(STATIC / "index.html")
