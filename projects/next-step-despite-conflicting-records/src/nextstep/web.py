"""The page and its few routes. The page reads through the MCP server, as an agent would."""

from __future__ import annotations

import asyncio
import json
import re
from collections import OrderedDict
from pathlib import Path

import jsonschema
from mcp.shared.memory import create_connected_server_and_client_session as connect
from starlette.applications import Starlette
from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

from . import DUE, SETTINGS, TODAY, draft
from .desk import Desk
from .engine import SQL
from .mcp_server import build_server
from .view import day

HERE = Path(__file__).resolve().parent
MAX_BODY, MAX_VISITORS = 2000, 500


class Refused(Exception):
    def __init__(self, status: int, message: str):
        self.status, self.message = status, message


class Visitors:
    """What each visitor changed, in memory only. Two visitors never see each other's."""

    def __init__(self):
        self.all: OrderedDict[str, dict] = OrderedDict()

    def get(self, key: str) -> dict:
        state = self.all.setdefault(key, {"arrived": set(), "tasks": {}})
        self.all.move_to_end(key)
        while len(self.all) > MAX_VISITORS:
            self.all.popitem(last=False)
        return state


def task_for(desk: Desk, p: dict, text: str) -> dict:
    """The body that would create a Salesforce Task. It is shown, never sent."""
    firm = desk.firms[p["firm"]]
    verbs = {"call": "Call", "mail": "Write to", "answer": "Answer", "wait": "Call", "pass": "Pass on",
             "close": "Close", "ask": "Check before contacting"}
    body = {"Subject": f"{verbs[p['step']]} {p['person'] or p['firm']}", "Status": "Not Started",
            "Priority": "Normal", "ActivityDate": p["until"] or DUE.isoformat()}
    if p["person"]:
        body["WhoId"] = f"(Id of the Contact {p['person']})"
    body["WhatId"] = f"(Id of the Account {firm.name})"
    body["OwnerId"] = f"(Id of the User {firm.parent_owner if p['step'] == 'pass' else 'Noor Haddad'})"
    body["Description"] = f"{p['sentence']}\n\n{text}"
    return body


def build_app(desk: Desk | None = None) -> Starlette:
    desk = desk or Desk()
    server = build_server(desk)
    visitors = Visitors()
    counts = json.loads((HERE / "data" / "counts.json").read_text())
    loose = json.loads((HERE / "data" / "loose_drafts.json").read_text())
    one_at_a_time = asyncio.Lock()  # the machine is small and each question builds its own database

    # The same for every visitor, so it is worked out once and not once per visit.
    held = [{"firm": d["firm"], "text": d["text"], "not_in_facts": draft.check(d["text"], p)}
            for d in loose for p in [desk.propose(d["firm"], d["setting"])]]
    first_visit = {"firms": [{"name": n, "lines": desk.lines(n)} for n in desk.firm_names],
                   "today": day(TODAY, weekday=True), "counts": counts, "sql": SQL,
                   "held": [h for h in held if h["not_in_facts"]]}

    async def ask_agent(firm: str, setting: str, new_entry: bool, with_claims: bool = False):
        args = {"firm": firm, "setting": setting, "new_entry": new_entry}
        async with one_at_a_time, connect(server) as client:
            schemas = {t.name: t.outputSchema for t in (await client.list_tools()).tools}
            out = []
            for tool in ["propose_next_step"] + (["get_firm_facts"] if with_claims else []):
                result = await client.call_tool(tool, args)
                if result.isError:
                    raise Refused(422, "The facts could not be read.")
                jsonschema.validate(result.structuredContent, schemas[tool])
                out.append(result.structuredContent)
        return out

    async def read(request: Request) -> tuple[dict, dict]:
        visitor = request.headers.get("x-visitor", "")
        if not re.fullmatch(r"[A-Za-z0-9-]{8,64}", visitor):
            raise Refused(422, "Reload the page and try again.")
        raw = b""
        async for chunk in request.stream():
            raw += chunk
            if len(raw) > MAX_BODY:
                raise Refused(413, "That request is too long.")
        try:
            body = json.loads(raw or b"{}")
        except (ValueError, RecursionError):
            raise Refused(422, "That request cannot be read.") from None
        if not isinstance(body, dict):
            raise Refused(422, "That request cannot be read.")
        return visitors.get(visitor), body

    def firm_of(body: dict) -> str:
        if body.get("firm") not in desk.firm_names:
            raise Refused(422, "Pick one of the six firms.")
        return body["firm"]

    def setting_of(body: dict) -> str:
        if body.get("setting") not in SETTINGS:
            raise Refused(422, "Pick one of the three choices.")
        return body["setting"]

    async def health(request):
        return JSONResponse({"ok": True})

    async def index(request):
        return FileResponse(HERE / "static" / "index.html", headers={"Cache-Control": "no-cache"})

    async def start(request):
        return JSONResponse(first_visit)

    async def next_step(request):
        state, body = await read(request)
        firm, setting = firm_of(body), setting_of(body)
        new_entry = firm in state["arrived"]
        p, facts = await ask_agent(firm, setting, new_entry, with_claims=True)
        written = await run_in_threadpool(draft.write, p)
        return JSONResponse({"proposal": p, "draft": written, "claims": facts["claims"],
                             "arrived": desk.new_entry_text(firm, setting) if new_entry else ""})

    async def arrive(request):
        state, body = await read(request)
        firm, setting = firm_of(body), setting_of(body)
        state["arrived"].add(firm)
        return JSONResponse({"arrived": await run_in_threadpool(desk.new_entry_text, firm, setting)})

    async def yes(request):
        state, body = await read(request)
        firm, setting, version = firm_of(body), setting_of(body), str(body.get("version", ""))
        (p,) = await ask_agent(firm, setting, firm in state["arrived"])
        if version != p["version"]:
            changed = desk.new_entry_text(firm, setting) if firm in state["arrived"] else "The records changed."
            return JSONResponse({"error": "Your yes was for older facts, so nothing was prepared.",
                                 "changed": changed}, status_code=409)
        written = await run_in_threadpool(draft.write, p)
        # No await between the look and the store, so two presses make one task.
        key = (firm, setting, version)
        again = key in state["tasks"]
        if not again:
            state["tasks"][key] = task_for(desk, p, written["text"])
        return JSONResponse({"task": state["tasks"][key], "again": again, "tasks": len(state["tasks"])})

    async def reset(request):
        state, _ = await read(request)
        state["arrived"].clear()
        state["tasks"].clear()
        return JSONResponse({"ok": True})

    async def refused(request, exc: Refused):
        return JSONResponse({"error": exc.message}, status_code=exc.status)

    return Starlette(
        routes=[Route("/health", health), Route("/", index), Route("/api/start", start),
                Route("/api/next", next_step, methods=["POST"]), Route("/api/arrive", arrive, methods=["POST"]),
                Route("/api/yes", yes, methods=["POST"]), Route("/api/reset", reset, methods=["POST"]),
                Mount("/static", StaticFiles(directory=HERE / "static"))],
        exception_handlers={Refused: refused})
