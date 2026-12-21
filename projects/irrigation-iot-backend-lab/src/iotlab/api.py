from __future__ import annotations

import time
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, Response

from . import infra, lambdas, monitoring
from .apigw import ROUTES, invoke
from .iot import IotCore
from .scenario import run_scenario
from .store import Store

STATIC = Path(__file__).parent / "static"


def build() -> tuple[Store, IotCore, lambdas.Context]:
    store, iot = Store(), IotCore()
    ctx = lambdas.Context(store, iot)
    iot.add_rule("telemetry", "irrigation/+/telemetry", lambda m: lambdas.ingest_telemetry({"topic": m.topic, "payload": m.payload}, ctx))
    return store, iot, ctx


app = FastAPI(title="irrigation-iot-backend-lab")
app.state.world = build()


def world():
    return app.state.world


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.api_route("/api/{path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
async def gateway(path: str, request: Request):
    body = (await request.body()).decode() or None
    r = invoke(request.method, "/" + path, body, world()[2])
    return Response(r["body"], status_code=r["statusCode"], headers=r["headers"], media_type="application/json")


@app.post("/iot/publish")
async def publish(request: Request):
    data = await request.json()
    if not isinstance(data, dict) or not isinstance(data.get("topic"), str) or not isinstance(data.get("payload"), dict):
        return JSONResponse({"error": "need topic (string) and payload (object)"}, status_code=422)
    return world()[1].publish(data["topic"], data["payload"])


@app.get("/iot/shadow/{thing}")
def shadow(thing: str):
    return world()[1].shadow(thing)


@app.get("/iot/log")
def iot_log():
    iot = world()[1]
    return {"messages": iot.log[-30:], "dead_letters": iot.dead_letters}


@app.get("/monitoring/alarms")
def alarms(now: float | None = None):
    store, iot, _ = world()
    return {"alarms": monitoring.evaluate(store, now if now is not None else time.time(), len(iot.dead_letters)), "definitions": monitoring.ALARMS}


@app.get("/infra/review")
def infra_review():
    return infra.review()


@app.get("/routes")
def routes():
    return [{"method": m, "path": p, "lambda": f} for m, p, f in ROUTES]


@app.post("/scenario")
def scenario():
    app.state.world = build()
    return run_scenario(*app.state.world)
