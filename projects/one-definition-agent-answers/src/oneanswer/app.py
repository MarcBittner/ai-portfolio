"""The page and its two routes. The MCP endpoint is mounted beside them and needs a token."""

import shutil
import tempfile
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from mcp.server.transport_security import TransportSecuritySettings
from pydantic import BaseModel

from oneanswer import agent, metric, seed, server
from oneanswer import contract as signs
from oneanswer.lake import Lake

STATIC = Path(__file__).parent / "static"


class Ask(BaseModel):
    question: Literal["own_count", "by_clinic", "names", "other_firm", "no_definition"]
    finished: Literal["passed_test", "opened_last_page"] = "passed_test"
    window: Literal["calendar_year", "days_365"] = "calendar_year"
    sign: bool = True
    load: Literal["arrived", "renamed", "empty_ids"] = "arrived"


def fresh_lake() -> Lake:
    # Emptied first: a restarted container keeps /tmp, and old table versions would shift the numbering.
    root = Path(tempfile.gettempdir()) / "oneanswer-lake"
    shutil.rmtree(root, ignore_errors=True)
    return Lake.build(root)


def create_app(lake: Lake | None = None) -> FastAPI:
    lake = lake or fresh_lake()
    mcp = server.build(lake)
    # The token is the guard; the host name differs behind every proxy.
    mcp_app = mcp.streamable_http_app(stateless_http=True, json_response=True, transport_security=(
        TransportSecuritySettings(enable_dns_rebinding_protection=False)))

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        async with mcp.session_manager.run():
            yield

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.state.mcp_app = mcp_app

    @app.get("/")
    def page() -> FileResponse:
        return FileResponse(STATIC / "index.html")

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok"}

    @app.get("/api/start")
    def start() -> dict:
        return {"questions": [{"id": q, "firm": seed.FIRMS[firm][0], "text": text}
                              for q, (firm, text, _, _) in agent.QUESTIONS.items()],
                "now": f"{seed.NOW:%d %B %Y, %H:%M}"}

    @app.post("/api/ask")
    async def ask(body: Ask) -> dict:
        firm = agent.QUESTIONS[body.question][0]
        chosen = signs.Signs(body.finished, body.window, body.sign)
        contract = signs.for_signs(chosen)
        call = agent.choose(body.question)
        token = server.mint(firm, chosen, body.load)
        [reply] = await agent.call_many(app, token, [(call["tool"], call["arguments"])])
        report = raw = None
        if firm == "bluefinch":
            figure = metric.count(lake, body.load, firm, contract)
            report = {k: figure.get(k) for k in ("value", "of", "message", "definition")}
            raw = metric.raw_counts(lake, body.load, firm, contract)
        state = lake.state(body.load)
        return {"firm": seed.FIRMS[firm][0], "call": call, "answer": reply["structured"], "report": report,
                "raw": raw, "gate": {"held": state.held, "failed": state.reasons, "passed": state.checks},
                "contract": signs.excerpt(contract)}

    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    app.mount("/", mcp_app)
    return app
