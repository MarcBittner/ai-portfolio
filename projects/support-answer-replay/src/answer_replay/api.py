import os
import tempfile
import threading
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, Response, UploadFile
from fastapi.responses import JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from mcp import Client
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from . import android, llm, mcp_server
from .answers import BadAnswer, parse, parse_many
from .check import check
from .evaluate import evaluate
from .libraries import Libraries
from .library import DATA, SAMPLE_BUILDS, BadMap, read_map
from .service import Service, Unknown
from .store import Refusal

WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
MAX_BODY = 5 * 1024 * 1024
MAX_ANSWERS = 500
COOKIE = "library"


class Asked(BaseModel):
    question: str = Field(min_length=1, max_length=300)
    build: str = Field(max_length=40)
    facts: dict[str, str] = Field(default={}, max_length=8)
    conversation_id: str | None = Field(default=None, max_length=64)


class OneScreen(BaseModel):
    xml: str = Field(min_length=1, max_length=2_000_000)
    answer: str = Field(min_length=1, max_length=20_000)


class BodyLimit:
    """Refuses a body that is too large before any of it is parsed or put on disk."""

    def __init__(self, app, limit: int):
        self.app, self.limit = app, limit

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] not in ("POST", "PUT", "PATCH"):
            return await self.app(scope, receive, send)
        parts, size, more = [], 0, True
        while more:
            message = await receive()
            if message["type"] != "http.request":
                return None
            size += len(message.get("body", b""))
            if size > self.limit:
                problem = JSONResponse({"detail": f"More than {self.limit // 1024 // 1024} MB was sent"}, 413)
                return await problem(scope, receive, send)
            parts.append(message.get("body", b""))
            more = message.get("more_body", False)
        body, sent = b"".join(parts), False

        async def again():
            nonlocal sent
            if sent:
                return await receive()
            sent = True
            return {"type": "http.request", "body": body, "more_body": False}
        return await self.app(scope, again, send)


def create_app(folder: Path | None = None, chat: llm.Chat | None = None) -> FastAPI:
    libraries = Libraries(folder or Path(os.environ.get("DATA_DIR", tempfile.gettempdir())) / "support-answer-replay",
                          chat or llm.configured())
    tools = mcp_server.server(mcp_server.from_address(libraries))
    mcp_app = tools.streamable_http_app(streamable_http_path="/mcp", stateless_http=True, json_response=True,
                                        transport_security=mcp_server.security())
    one_check = threading.Lock()

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        async with tools.session_manager.run():
            yield

    app = FastAPI(title="Support answer replay", lifespan=lifespan)
    app.state.libraries = libraries
    app.add_middleware(BodyLimit, limit=MAX_BODY)
    # The MCP route itself, not a mount: a mount would answer /mcp with a redirect that some clients refuse.
    app.router.routes.extend(mcp_app.routes)

    @app.exception_handler(Refusal)
    async def refused(_: Request, e: Refusal) -> JSONResponse:
        return JSONResponse({"detail": str(e)}, 409)

    @app.exception_handler(Unknown)
    async def unknown(_: Request, e: Unknown) -> JSONResponse:
        return JSONResponse({"detail": str(e)}, 404)

    def own_copy(request: Request, response: Response) -> Service:
        service = libraries.of_visitor(request.cookies.get(COOKIE))
        if service is None:
            key, service = libraries.new()
            response.set_cookie(COOKIE, key, max_age=24 * 3600, httponly=True, samesite="lax")
        return service

    Own = Annotated[Service, Depends(own_copy)]

    @app.get("/health")
    def health() -> dict:
        with libraries.sample.store.read() as c:
            return {"status": "ok", "builds": len(libraries.sample.store.builds(c))}

    @app.get("/api/overview")
    def overview(service: Own) -> dict:
        return service.overview()

    @app.post("/api/builds/{build}/replay")
    def replay(build: str, service: Own) -> dict:
        return service.replay(build)

    @app.post("/api/builds/{build}/publish", status_code=201)
    def publish(build: str, service: Own) -> dict:
        return service.publish(build)

    @app.get("/api/builds/{build}/answers/{answer}")
    def answer(build: str, answer: str, service: Own) -> dict:
        return service.answer(answer, build)

    @app.post("/api/answers/{answer}/repair")
    def draft(answer: str, service: Own) -> dict:
        return service.draft(answer)

    @app.post("/api/repairs/{repair}/{decision}")
    def decide(repair: str, decision: Literal["approve", "reject", "redraft"], service: Own) -> dict:
        return service.decide(repair, decision)

    @app.post("/api/ask")
    async def ask(q: Asked, service: Own) -> dict:
        """The page is an MCP client too: same tool, same result, without the network in between."""
        arguments = {k: v for k, v in q.model_dump().items() if v}
        async with Client(mcp_server.server(lambda _: service)) as client:
            result = await client.call_tool("get_verified_steps", arguments)
        raw = result.model_dump(mode="json", by_alias=True, exclude_none=True)
        if result.is_error:
            raise HTTPException(422, result.content[0].text if result.content else "The tool refused the request")
        return {"request": {"method": "tools/call", "params": {"name": "get_verified_steps", "arguments": arguments}},
                "result": raw, "reply": result.structured_content}

    @app.post("/api/check")
    async def check_files(new_map: Annotated[UploadFile, File()], old_map: Annotated[UploadFile | None, File()] = None,
                          answers: Annotated[list[UploadFile] | None, File()] = None,
                          pasted: Annotated[str, Form()] = "") -> dict:
        texts = {f.filename or f"file {n}": (await f.read()).decode("utf-8", "replace")
                 for n, f in enumerate(answers or [], 1) if (f.filename or "").lower().endswith((".md", ".markdown", ".txt"))}
        if pasted.strip():
            texts["pasted text"] = pasted
        maps = await new_map.read(), await old_map.read() if old_map and old_map.filename else None

        def run() -> dict:
            try:
                new = read_map(maps[0], "The new map")
                old = read_map(maps[1], "The old map") if maps[1] else None
            except BadMap as e:
                raise HTTPException(422, str(e)) from None
            found, problems = parse_many(texts)
            if not found:
                raise HTTPException(422, "No answer could be read. " + "; ".join(problems[:5]))
            if len(found) > MAX_ANSWERS:
                raise HTTPException(422, f"This page takes up to {MAX_ANSWERS} answers. Use the command for more.")
            with one_check:
                return {**check(new, found, old, limit=5_000, budget=300_000), "could_not_read": problems}
        return await run_in_threadpool(run)

    @app.post("/api/screen-check")
    def screen_check(s: OneScreen) -> android.ScreenCheck:
        try:
            return android.check_screen(s.xml, parse(s.answer))
        except (android.BadDump, BadAnswer) as e:
            raise HTTPException(422, str(e)) from None

    @app.post("/api/evaluation")
    def evaluation() -> dict:
        with one_check:
            return evaluate()

    @app.get("/api/samples/{name}")
    def sample(name: str) -> PlainTextResponse:
        if name in [f"{b}.json" for b in SAMPLE_BUILDS]:
            text = (DATA / "maps" / name).read_text(encoding="utf-8")
        elif name in ("format.md", "screen.xml"):
            text = (DATA / name).read_text(encoding="utf-8")
        elif name == "answer.md":
            text = (DATA / "answers" / "A-15.md").read_text(encoding="utf-8")
        elif name == "answers.md":
            text = "\n".join(p.read_text(encoding="utf-8") for p in sorted((DATA / "answers").glob("*.md")))
        else:
            raise HTTPException(404, "No such sample")
        return PlainTextResponse(text, headers={"content-disposition": f'attachment; filename="{name}"'})

    @app.post("/api/reset")
    def reset(service: Own) -> dict:
        service.reset()
        return service.overview()

    if WEB.is_dir():
        app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
    return app
