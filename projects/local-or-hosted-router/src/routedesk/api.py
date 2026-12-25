"""Web app: the MCP endpoint at /mcp, the eval, the adoption view and the page."""
import contextlib
import uuid
from pathlib import Path

import jsonschema
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field
from starlette.routing import Route

from . import checks, gateway, router, tools
from .server import http_manager
from .teams import TOKENS

PAGE = Path(__file__).parent / "static" / "index.html"
ACTION = router.DATA.parent / "actions" / "route-eval-gate" / "action.yml"
WORKFLOW = router.DATA.parent / "docs" / "example-workflow.yml"
MAX_BODY = 20_000


class McpEndpoint:
    manager = None

    async def __call__(self, scope, receive, send) -> None:
        length = dict(scope["headers"]).get(b"content-length", b"0")
        if scope["method"] != "POST":
            await JSONResponse({"detail": "Send JSON-RPC with POST."}, status_code=405)(scope, receive, send)
        elif not length.isdigit() or not 0 < int(length) <= MAX_BODY:
            await JSONResponse({"detail": "Request body missing or too large."}, status_code=413)(scope, receive, send)
        else:
            await self.manager.handle_request(scope, receive, send)


class RouteIn(BaseModel):
    prompt: str = Field(min_length=1, max_length=tools.MAX_PROMPT)
    kind: str = "other"
    threshold: int = Field(router.DEFAULT_THRESHOLD, ge=0, le=101)


class RunIn(BaseModel):
    task_id: str | None = None
    prompt: str = Field("", max_length=tools.MAX_PROMPT)


class ToolIn(BaseModel):
    token: str = Field("", max_length=100)
    name: str = Field(max_length=60)
    arguments: dict = {}


def create_app() -> FastAPI:
    calls = tools.Calls()
    endpoint = McpEndpoint()

    @contextlib.asynccontextmanager
    async def lifespan(_app: FastAPI):
        endpoint.manager = http_manager(calls)
        async with endpoint.manager.run():
            yield

    app = FastAPI(title="Local or hosted router", lifespan=lifespan)
    app.router.routes.append(Route("/mcp", endpoint=endpoint))

    def visitor(request: Request, response: Response) -> str:
        vid = request.cookies.get("visitor", "")
        if not (len(vid) == 32 and vid.isalnum()):
            vid = uuid.uuid4().hex
            response.set_cookie("visitor", vid, max_age=21600, httponly=True, samesite="lax")
        response.headers["cache-control"] = "private, no-store"
        return vid

    @app.get("/", include_in_schema=False)
    def page() -> FileResponse:
        return FileResponse(PAGE)

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok"}

    @app.get("/api/setup")
    def setup() -> dict:
        return {
            "kinds": router.KINDS, "threshold": router.DEFAULT_THRESHOLD,
            "samples": [{"id": t["id"], "kind": t["kind"], "prompt": t["prompt"]} for t in router.tasks() if t["split"] == "test"],
            "tools": [{"name": n, **t} for n, t in tools.TOOLS.items()], "tokens": TOKENS,
            "action": ACTION.read_text(), "workflow": WORKFLOW.read_text(),
        }

    @app.post("/api/route")
    def route(body: RouteIn) -> dict:
        return router.route(body.prompt, body.kind if body.kind in router.KINDS else "other", body.threshold)

    @app.get("/api/eval")
    def evaluate(threshold: int = router.DEFAULT_THRESHOLD, split: str = "test") -> dict:
        if split not in ("test", "dev", "all") or not 0 <= threshold <= 101:
            raise HTTPException(422, "split is test, dev or all; threshold is 0 to 101")
        return router.evaluate(threshold, split)

    @app.post("/api/run")
    def run(body: RunIn, request: Request, response: Response) -> dict:
        task = next((t for t in router.tasks() if t["id"] == body.task_id), None)
        prompt = task["prompt"] if task else body.prompt
        if not prompt:
            raise HTTPException(422, "Give a task_id or a prompt.")
        answer = gateway.ask(prompt, visitor(request, response))
        if answer is None:
            raise HTTPException(424, "No model answered just now. The recorded answers below are unaffected.")
        out = {"answer": answer[0][:1500], "answered_by": answer[1]}
        if task:
            out["passed"] = checks.passed(task["check"], answer[0])
        return out

    @app.get("/api/recorded/{task_id}")
    def recorded(task_id: str) -> dict:
        if task_id not in router.outcomes():
            raise HTTPException(404, "No such task.")
        return {m: {"model": router.results(m)["model"], "answer": router.results(m)["answers"][task_id]["answer"], "passed": router.outcomes()[task_id][m]}
                for m in ("local", "hosted")}

    @app.post("/api/tool")
    def tool(body: ToolIn, request: Request, response: Response) -> dict:
        vid = visitor(request, response)
        spec = tools.TOOLS.get(body.name)
        if spec:
            try:
                jsonschema.validate(body.arguments, spec["schema"])
            except jsonschema.ValidationError as e:
                return {"isError": True, "result": {"error": e.message[:200]}}
        ok, result = tools.call(calls, TOKENS.get(body.token), vid, body.name, body.arguments)
        return {"isError": not ok, "result": result}

    @app.get("/api/adoption")
    def adoption(request: Request, response: Response) -> dict:
        return {"teams": tools.adoption("platform", calls.of(visitor(request, response)))}

    return app


app = create_app()
