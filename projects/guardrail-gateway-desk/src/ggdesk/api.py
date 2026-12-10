from collections import Counter
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from ggdesk import gateway, handoff, release

Detector = Literal["current", "research_raw", "keywords", "research_adapted"]
app = FastAPI(title="guardrail-gateway-desk", version="0.1.0")


class GuardRequest(BaseModel):
    text: str = Field(max_length=4000)


def _guard(body: GuardRequest, key: str) -> dict:
    # Per-request counter: the public demo must not let one visitor exhaust a limit.
    result = gateway.check(key, body.text, Counter())
    if result["status"] != 200:
        raise HTTPException(result["status"], result["outcome"])
    return result


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/v1/guard")
def guard_v1(body: GuardRequest, x_api_key: str = Header("")) -> dict:
    return gateway.v1_body(_guard(body, x_api_key))


@app.post("/v2/guard")
def guard_v2(body: GuardRequest, x_api_key: str = Header("")) -> dict:
    r = _guard(body, x_api_key)
    return {"verdict": "block" if r["findings"] else "allow", "tenant": r["tenant"],
            "findings": r["findings"], "trace": r["trace"]}


@app.get("/api/replay")
def replay(detector: Detector = "current") -> dict:
    return gateway.replay(detector)


@app.get("/api/gate")
def gate(candidate: Detector) -> dict:
    return release.gate(candidate)


@app.post("/api/handoff/{ticket}")
def draft(ticket: Literal["blocked", "missed"]) -> dict:
    return handoff.draft(ticket)


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(Path(__file__).parent / "static" / "index.html")
