from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from pocbench import data, flow, query

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="Prospect POC Workbench", docs_url=None, redoc_url=None)

Event = Literal["hired", "moved", "left"]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Filter(Strict):
    filter: str = ""


class Rule(Strict):
    trigger: Event
    filter: str = ""
    actions: list[Literal[tuple(flow.ACTIONS)]] = Field(min_length=1, max_length=len(flow.ACTIONS))


class Incoming(Strict):
    event: Event
    employee_id: str = Field(pattern=r"^E\d{4}$")
    rule: Rule


def error(status, message):
    return JSONResponse({"error": message}, status_code=status)


@app.exception_handler(RequestValidationError)
async def invalid(request: Request, exc: RequestValidationError):
    first = exc.errors()[0]
    if first["type"] == "json_invalid":
        return error(400, "body: not valid JSON")
    where = ".".join(str(p) for p in first["loc"][1:]) or "body"
    return error(422, f"{where}: {first['msg']}")


@app.exception_handler(query.QueryError)
async def bad_query(request: Request, exc: query.QueryError):
    return error(422, str(exc))


@app.middleware("http")
async def guard(request: Request, call_next):
    length = request.headers.get("content-length", "0")
    if request.method == "POST" and (not length.isdecimal() or int(length) > 4000):
        return error(413, "body: at most 4000 bytes, with a Content-Length")
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "private, no-store"
    return response


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/meta")
def meta():
    return {"fields": list(query.FIELDS), "triggers": flow.TRIGGERS,
            "actions": {k: {"label": v[0], "how": v[1]} for k, v in flow.ACTIONS.items()}}


@app.post("/api/query")
def run_query(body: Filter):
    sql, values, found = query.run(data.connect(), body.filter)
    return {"sql": sql, "values": values, "rows": found, "total": len(data.rows()[0])}


@app.post("/api/preview")
def preview(rule: Rule):
    _, _, found = query.run(data.connect(), rule.filter)
    return {"matches": [{"employee_id": r["employee_id"], "name": r["name"], "department": r["department"]}
                        for r in found]}


@app.post("/api/events")
def events(body: Incoming):
    db = data.connect()
    if not db.execute("SELECT 1 FROM hr WHERE employee_id = ?", (body.employee_id,)).fetchone():
        raise HTTPException(404, f"employee_id: no person {body.employee_id}")
    return flow.evaluate(db, body.rule.model_dump(), body.event, body.employee_id)


@app.exception_handler(HTTPException)
async def http_error(request: Request, exc: HTTPException):
    return error(exc.status_code, exc.detail)


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
