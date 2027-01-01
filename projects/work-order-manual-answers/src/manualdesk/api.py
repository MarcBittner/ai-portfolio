from __future__ import annotations

import re
import secrets
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Request, Response
from fastapi.responses import FileResponse
from pydantic import BaseModel

from manualdesk import budget, corpus, evaluate, model, service

LIMITS = (0.50, 0.10, 0.02, 0.0)
PAGE = Path(__file__).with_name("static") / "index.html"

app = FastAPI(title="Work order manual answers", docs_url=None, redoc_url=None, openapi_url=None)
desk = service.Desk()


class Ask(BaseModel):
    order: int
    change: str = ""
    limit: Literal[0.50, 0.10, 0.02, 0.0] = 0.50


def visitor(request: Request, response: Response) -> str:
    sid = request.cookies.get("visitor", "")
    if not re.fullmatch(r"[0-9a-f]{32}", sid):
        sid = secrets.token_hex(16)
        response.set_cookie("visitor", sid, httponly=True, samesite="lax")
    return sid


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def page():
    return FileResponse(PAGE)


@app.get("/api/start")
def start(request: Request, response: Response):
    days = sorted(r["recorded_on"] for r in model._recorded().values())
    return {
        "orders": [{"number": o.number, "title": o.title, "plain": o.plain, "question": o.question}
                   for o in corpus.ORDERS],
        "changes": [{"value": c, "label": corpus.change_label(c)} for c in corpus.CHANGES],
        "limits": LIMITS,
        "pages": len(corpus.BASE),
        "spent": desk.budget.spent(visitor(request, response)),
        "price": {"input": budget.PRICE_IN, "output": budget.PRICE_OUT, "source": budget.PRICE_SOURCE,
                  "read_on": budget.PRICE_READ_ON},
        "recorded_on": days[-1] if days else "",
        "live": bool(model.gateway()),
    }


@app.post("/api/ask")
def ask(body: Ask, request: Request, response: Response):
    if body.order not in {o.number for o in corpus.ORDERS} or body.change not in corpus.CHANGES:
        response.status_code = 422
        return {"detail": "Unknown work order or change."}
    return service.ask(desk, visitor(request, response), body.order, body.change, body.limit)


@app.post("/api/reset")
def reset(request: Request, response: Response):
    desk.budget.reset(visitor(request, response))
    return {"spent": 0}


@app.get("/api/testset")
def testset():
    return evaluate.run()
