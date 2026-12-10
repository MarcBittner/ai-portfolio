from __future__ import annotations

import itertools
import threading
import time
from collections import deque
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import agent, claims, evals, llm, offer
from .data import LEADS, LENDER, SHEETS

app = FastAPI(title="Lender outreach claim gate")
STATIC = Path(__file__).parent / "static"
QUEUE: dict[int, dict] = {}
SENT: deque[dict] = deque(maxlen=100)
FLAGGED: deque[tuple[str, str]] = deque(maxlen=10)
OPTED_OUT: set[str] = set()
AUDIT: deque[dict] = deque(maxlen=200)
COUNTS = {"drafts": 0, "model_drafts_rejected": 0, "sends_blocked": 0, "opt_outs": 0}
STATE = {"sheet": "v1"}
IDS = itertools.count(1)
LOCK = threading.Lock()


class RunIn(BaseModel):
    lead: str
    message: str = Field(min_length=1, max_length=500)


class DecideIn(BaseModel):
    decision: str = Field(pattern="^(approve|reject)$")
    reply: str = Field(min_length=1, max_length=700)


class SheetIn(BaseModel):
    sheet: str


def _log(event: str, detail: str) -> None:
    AUDIT.appendleft({"at": time.strftime("%H:%M:%S", time.gmtime()), "event": event, "detail": detail})


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health() -> dict:
    return {"ok": True, "llm_gateway": llm.enabled()}


@app.get("/api/meta")
def meta() -> dict:
    return {"lender": LENDER, "leads": LEADS, "sheets": SHEETS, "sheet": STATE["sheet"],
            "versions": {k: {"label": v["label"], "change": v["change"]} for k, v in evals.VERSIONS.items()}}


@app.post("/api/run")
def run(body: RunIn, request: Request) -> dict:
    if body.lead not in LEADS:
        raise HTTPException(404, "unknown lead")
    visitor = request.headers.get("x-forwarded-for", request.client.host if request.client else "").split(",")[0].strip()
    lead = {**LEADS[body.lead], "opted_out": body.lead in OPTED_OUT}
    out = agent.run(lead, body.message, SHEETS[STATE["sheet"]], visitor)
    out["id"], out["lead"] = next(IDS), body.lead
    with LOCK:
        if out["status"] == "opted out":
            OPTED_OUT.add(body.lead)
            for k in [k for k, v in QUEUE.items() if v["lead"] == body.lead]:
                del QUEUE[k]
            COUNTS["opt_outs"] += 1
        else:
            QUEUE[out["id"]] = out
            while len(QUEUE) > 100:
                QUEUE.pop(next(iter(QUEUE)))
            COUNTS["drafts"] += 1
            COUNTS["model_drafts_rejected"] += bool(out["rejected_draft"])
    _log(out["status"], f"#{out['id']} {LEADS[body.lead]['business']}")
    return out


@app.post("/api/drafts/{draft_id}/decide")
def decide(draft_id: int, body: DecideIn) -> dict:
    with LOCK:
        item = QUEUE.get(draft_id)
        if item is None:
            raise HTTPException(409, "not waiting for review (already decided, or the lead opted out)")
        lead_id = item["lead"]
        if body.decision == "approve":
            sheet = SHEETS[STATE["sheet"]]
            bad = claims.failures(body.reply, LEADS[lead_id], sheet, offer.match(LEADS[lead_id], sheet))
            if bad:
                COUNTS["sends_blocked"] += 1
                _log("send blocked", f"#{draft_id}: {', '.join(c['name'] for c in bad)}")
                raise HTTPException(422, "Not sent. " + " ".join(p + "." for c in bad for p in c["problems"]))
            SENT.appendleft({"id": draft_id, "lead": lead_id, "text": body.reply, "sheet": STATE["sheet"]})
            status = "approved and sent (simulated)"
        else:
            FLAGGED.append((lead_id, body.reply))
            status = "rejected: added to the eval set"
        del QUEUE[draft_id]
    _log(status, f"#{draft_id}")
    return {"status": status}


@app.get("/api/gate/{version}")
def gate(version: str) -> dict:
    if version not in evals.VERSIONS:
        raise HTTPException(404, "unknown version")
    return evals.gate(version, list(FLAGGED))


def _recheck() -> list[dict]:
    sheet = SHEETS[STATE["sheet"]]
    out = []
    for m in list(SENT):
        lead = LEADS[m["lead"]]
        bad = claims.failures(m["text"], lead, sheet, offer.match(lead, sheet))
        out.append({"id": m["id"], "business": lead["business"], "sent_under": m["sheet"], "ok": not bad, "problems": [p for c in bad for p in c["problems"]]})
    return out


@app.get("/api/production")
def production() -> dict:
    checked = _recheck()
    return {**COUNTS, "sheet": STATE["sheet"], "sheet_label": SHEETS[STATE["sheet"]]["label"], "waiting": len(QUEUE), "sent": len(checked),
            "now_wrong": [c for c in checked if not c["ok"]], "audit": list(AUDIT)[:8]}


@app.post("/api/sheet")
def set_sheet(body: SheetIn) -> dict:
    if body.sheet not in SHEETS:
        raise HTTPException(404, "unknown sheet")
    STATE["sheet"] = body.sheet
    _log("offer sheet changed", SHEETS[body.sheet]["label"])
    return production()


@app.post("/api/reset")
def reset() -> dict:
    with LOCK:
        for c in (QUEUE, SENT, FLAGGED, OPTED_OUT, AUDIT):
            c.clear()
        COUNTS.update(dict.fromkeys(COUNTS, 0))
        STATE["sheet"] = "v1"
    return {"ok": True}
