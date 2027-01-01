"""The web server. The checks on a repair are made here, not on the page."""

from __future__ import annotations

import json
import os
import secrets
import threading
from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import repair, report

STATIC = Path(__file__).with_name("static")
COUNT = Path(__file__).with_name("count.json")
COOKIE = "visitor"
MAX_VISITORS = 500


class Approval(BaseModel):
    week: int = Field(ge=1, le=2)
    choice: str = Field(max_length=12)
    customer: str = Field(max_length=8)
    yes: bool = False


class Visitors:
    """Approvals per visitor, in memory only. The oldest is dropped when full."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.seen: OrderedDict[str, dict] = OrderedDict()

    def state(self, visitor: str) -> dict:
        state = self.seen.setdefault(visitor, {})
        self.seen.move_to_end(visitor)
        while len(self.seen) > MAX_VISITORS:
            self.seen.popitem(last=False)
        return state


def create_app(broken_first: bool = False) -> FastAPI:
    """broken_first is a prepared fault for the tests: the first repaired server was never repaired."""
    app = FastAPI(title="Slow fault: who is next", docs_url=None, redoc_url=None, openapi_url=None)
    visitors = Visitors()

    def visitor_of(request: Request, response: Response) -> str:
        visitor = request.cookies.get(COOKIE, "")
        if not (10 <= len(visitor) <= 40):
            visitor = secrets.token_urlsafe(16)
            response.set_cookie(COOKIE, visitor, httponly=True, samesite="lax", max_age=86400)
        return visitor

    def check_week(week: int, choice: str) -> None:
        if week not in report.WEEKS:
            raise HTTPException(422, "There is a week 1 and a week 2.")
        if choice not in repair.CHOICES:
            raise HTTPException(422, "Unknown choice for when the repair may run.")

    def with_repairs(week: int, choice: str, state: dict) -> dict:
        out = report.result(week, choice)
        if "rows" not in out:
            return out
        _, _, obs, found, ahead = report.run(week)
        order = report.approval_order(obs, found, ahead, choice)
        done = state.get((week, choice), {"approved": [], "runs": []})
        stopped = any(not r["fell"] for r in done["runs"])
        waiting = order[len(done["approved"]) :]
        out["repairs"] = {
            "runs": done["runs"], "stopped": stopped, "total": len(order),
            "next": None if stopped or not waiting else {"customer": waiting[0], "name": obs.names[waiting[0]]},
        }
        return out

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok"}

    @app.get("/api/inputs")
    def inputs(week: int = 1) -> dict:
        check_week(week, "quiet")
        return report.inputs(week)

    @app.get("/api/result")
    def result(request: Request, response: Response, week: int = 1, choice: str = "quiet") -> dict:
        check_week(week, choice)
        visitor = visitor_of(request, response)
        with visitors.lock:
            return with_repairs(week, choice, visitors.state(visitor))

    @app.post("/api/approve")
    def approve(body: Approval, request: Request, response: Response) -> dict:
        check_week(body.week, body.choice)
        if not body.yes:
            raise HTTPException(409, "A repair needs a person's yes.")
        visitor = visitor_of(request, response)
        _, _, obs, found, ahead = report.run(body.week)
        plan = {p.customer: p for p in repair.plan(obs, found, ahead, body.choice)} if ahead else {}
        proposal = plan.get(body.customer)
        if proposal is None:
            raise HTTPException(409, "This customer is not on the list, so no repair is proposed for it.")
        cause = report.repair.recipients_not_failed(found)[body.customer]
        hour = report.repair.repair_hour(obs, body.customer, body.choice)
        refusal = repair.check(obs, body.customer, hour, cause)
        if refusal:
            raise HTTPException(409, refusal)
        order = report.approval_order(obs, found, ahead, body.choice)
        with visitors.lock:
            state = visitors.state(visitor)
            done = state.setdefault((body.week, body.choice), {"approved": [], "runs": []})
            if any(not r["fell"] for r in done["runs"]):
                raise HTTPException(409, "The first repair did not make the line fall, so the others stay shut.")
            if body.customer in done["approved"]:
                raise HTTPException(409, "This repair has already run.")
            expected = order[len(done["approved"])]
            if body.customer != expected:
                raise HTTPException(409, f"One at a time, in order: {obs.names[expected]} comes first.")
            approved = [*done["approved"], body.customer]
            done["runs"].append(report.repair_run(body.week, body.choice, approved, broken_first))
            done["approved"] = approved
            return with_repairs(body.week, body.choice, state)

    @app.post("/api/reset")
    def reset(request: Request, response: Response) -> dict:
        visitor = visitor_of(request, response)
        with visitors.lock:
            visitors.seen.pop(visitor, None)
        return {"status": "reset"}

    @app.get("/api/count")
    def count() -> dict:
        if not COUNT.exists():
            raise HTTPException(404, "The count has not been run.")
        return json.loads(COUNT.read_text())

    @app.get("/")
    def index() -> FileResponse:
        return FileResponse(STATIC / "index.html")

    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    return app


def main() -> None:
    import uvicorn

    report.run(1)  # done before the first visitor asks
    report.run(2)
    uvicorn.run(create_app(), host="0.0.0.0", port=int(os.environ.get("PORT", "8080")))
