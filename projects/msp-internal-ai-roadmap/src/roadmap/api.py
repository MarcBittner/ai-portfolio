from __future__ import annotations

import re
import time
from collections import deque
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import __version__, engine, llm
from .data import CLIENTS, TICKETS

app = FastAPI(title="Internal AI roadmap", version=__version__)
INDEX = Path(__file__).parent / "static" / "index.html"
CALLS: deque[float] = deque()
CALLS_PER_MINUTE = 12


class Ticket(BaseModel):
    client: str
    text: str = Field(min_length=3, max_length=600)
    use_model: bool = False


@app.get("/")
def index():
    return FileResponse(INDEX)


@app.get("/health")
def health():
    return {"status": "ok", "version": __version__, "tickets": len(TICKETS), "gateway": llm.configured()}


@app.get("/api/clients")
def clients():
    return {"clients": [{"key": k, **{f: v[f] for f in ("name", "sector", "rule", "hosted_model")}} for k, v in CLIENTS.items()],
            "samples": [{"id": t[0], "client": t[1], "text": t[2]} for t in (TICKETS[6], TICKETS[1], TICKETS[14], TICKETS[2])]}


@app.get("/api/pilot")
def pilot():
    return engine.pilot()


@app.get("/api/roadmap")
def roadmap(engineers: int = 2, rate: float = 55.0, measured: bool = False):
    if not (1 <= engineers <= 12 and 10 <= rate <= 500):
        raise HTTPException(422, "Engineers 1 to 12, hourly cost 10 to 500.")
    return engine.roadmap(engineers, rate, measured)


def second_opinion(result: dict, visitor: str) -> dict:
    now = time.monotonic()
    while CALLS and now - CALLS[0] > 60:
        CALLS.popleft()
    if len(CALLS) >= CALLS_PER_MINUTE:
        return {"used": False, "why": "Model limit reached for this minute. The rules answer stands."}
    CALLS.append(now)
    try:
        reply = llm.chat("Name the IT service desk queue for the ticket. Reply with one word from: " + ", ".join(engine.QUEUES) + ".",
                         result["redacted"], visitor, max_tokens=12, timeout=45.0)
    except llm.GatewayUnavailable:
        return {"used": False, "why": "No model answered. The rules answer stands."}
    named = {q for q in engine.QUEUES if re.search(rf"\b{q}\b", reply["text"].lower())}
    if len(named) != 1:
        return {"used": False, "why": "The model reply did not name one queue, so it was rejected.", "label": reply["label"] or reply["model"]}
    queue = named.pop()
    return {"used": True, "queue": queue, "agrees": queue == result["queue"], "label": reply["label"] or reply["model"]}


@app.post("/api/triage")
def triage(body: Ticket, request: Request):
    if body.client not in CLIENTS:
        raise HTTPException(422, "Unknown client.")
    result = engine.triage(body.text, body.client)
    if body.use_model:
        if not CLIENTS[body.client]["hosted_model"]:
            result["model"] = {"used": False, "why": "Not sent. This client allows no hosted model."}
        else:
            result["model"] = second_opinion(result, request.client.host if request.client else "")
            if result["model"]["used"] and not result["model"]["agrees"] and result["action"] == "auto-route":
                result["action"] = "technician"
                result["holds"] = ["The model and the rules name different queues."]
    return result
