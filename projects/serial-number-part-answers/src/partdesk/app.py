"""One process: the parts REST API, the MCP server at /mcp and the page."""

import contextlib
import logging
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from mcp.server.transport_security import TransportSecuritySettings
from pydantic import BaseModel, Field

from . import live, records, rest, skill
from .catalog import PART_TYPES, REGISTERED, UNREGISTERED, serial_text
from .mcp_server import build_server
from .questions import QUESTIONS

STATIC = Path(__file__).parent / "static"
log = logging.getLogger(__name__)
SERIALS = {
    model: [serial_text(model, n) for n in sorted([*numbers, UNREGISTERED[model]])]
    for model, numbers in REGISTERED.items()
}


class Lookup(BaseModel):
    serial: str = Field(max_length=20)
    part_type: str = Field(max_length=40)


def create_app() -> FastAPI:
    server = build_server()
    mcp_app = server.streamable_http_app(
        streamable_http_path="/mcp",
        stateless_http=True,
        json_response=True,
        max_request_body_size=20_000,
        # Public, read-only and without cookies, so any Host may reach it.
        transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
    )

    @contextlib.asynccontextmanager
    async def lifespan(_):
        async with server.session_manager.run():
            yield

    app = FastAPI(title="Spare parts", lifespan=lifespan, docs_url=None, redoc_url=None)
    app.include_router(rest.router)
    app.router.routes.extend(mcp_app.routes)

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.get("/")
    def page():
        return FileResponse(STATIC / "index.html")

    @app.get("/api/page/start")
    def start():
        return {
            "questions": [vars(q) for q in QUESTIONS.values()],
            "serials": SERIALS,
            "part_types": PART_TYPES,
            "prices": {"source": records.CACHING_PAGE, "opened": records.PRICES_OPENED, "per_mtok": records.PRICES},
        }

    @app.get("/api/page/run/{question_id}")
    def recorded(question_id: str, skill: bool = True):
        if question_id not in QUESTIONS:
            return rest.problem(404, "That question is not in the list.")
        return records.run(question_id, skill)

    @app.get("/api/page/evaluation")
    def evaluation():
        return records.evaluation()

    @app.get("/api/page/skill")
    def skill_files():
        return {"skill": skill.text(), "script": skill.SCRIPT.read_text()}

    @app.get("/api/page/tools")
    async def tools():
        try:
            return {"tools": await live.tool_list()}
        except Exception:
            log.exception("tool list failed")
            return rest.problem(424, "The tool server did not answer. Try again.")

    @app.post("/api/page/lookup")
    async def lookup(body: Lookup):
        if body.part_type not in PART_TYPES or not any(body.serial in serials for serials in SERIALS.values()):
            return rest.problem(422, "Pick a serial number and a part from the lists.")
        try:
            done = await live.lookup(body.serial, body.part_type)
        except Exception:
            log.exception("lookup failed")
            return rest.problem(424, "The tools did not answer, so no part is named. Try again.")
        return JSONResponse(records.view(body.serial, body.part_type, done["answer"], done["calls"]))

    app.mount("/static", StaticFiles(directory=STATIC, check_dir=False), name="static")
    return app
