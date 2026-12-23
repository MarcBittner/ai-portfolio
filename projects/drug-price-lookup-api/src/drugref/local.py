"""Stands in for API Gateway: turns each HTTP request into the event the Lambda handlers receive."""
import uuid
from pathlib import Path

from fastapi import FastAPI, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse

from . import db, handlers

app = FastAPI(title="Drug price lookup API")
PAGE = Path(__file__).with_name("index.html")
# Demo sign-in only. Deployed, the API Gateway JWT authorizer supplies these claims.
DEMO_TOKENS = {"Bearer demo-analyst": "analyst", "Bearer demo-member-services": "member_services"}


@app.get("/")
def page():
    return FileResponse(PAGE)


@app.get("/health")
def health():
    db.read("analyst", "SELECT 1 FROM approved.drugs LIMIT 1")
    return {"status": "ok"}


def mount(method: str, path: str, handler) -> None:
    async def route(request: Request):
        role = DEMO_TOKENS.get(request.headers.get("authorization", ""))
        body = await request.body()
        if len(body) > 4096:
            return Response('{"error":"Request too large"}', 413, media_type="application/json")
        event = {
            "version": "2.0", "routeKey": f"{method} {path}", "body": body.decode("utf-8", "replace"),
            "headers": dict(request.headers), "queryStringParameters": dict(request.query_params),
            "pathParameters": request.path_params,
            "requestContext": {"requestId": str(uuid.uuid4()),
                               "authorizer": {"jwt": {"claims": {"role": role} if role else {}}}},
        }
        out = await run_in_threadpool(handler, event, None)
        return Response(out["body"], out["statusCode"], out["headers"])

    app.add_api_route("/api" + path, route, methods=[method])


for (method_, path_), handler_ in handlers.ROUTES.items():
    mount(method_, path_, handler_)
