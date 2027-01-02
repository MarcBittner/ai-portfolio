"""Three routes for the page and one for a developer. Each request gets its own database in memory."""

import json
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import db, engine, night, xmlmsg

STATIC = db.HERE / "static"
FACTORS = {"none": None, "12": 12, "24": 24}
Rule = Literal["none", "12", "24"]

app = FastAPI(title="Order messages into a ledger", docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/static", StaticFiles(directory=STATIC), name="static")


class Run(BaseModel):
    rule: Rule = "none"


@app.get("/")
def page():
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/count")
def count():
    return json.loads((db.DATA / "count_result.json").read_text())


@app.post("/api/run")
def run(body: Run):
    return night.result(FACTORS[body.rule])


def _headers(request: Request, body: bytes):
    """The headers of a message: taken from the request, else read from the message itself."""
    said = {"tenant": "DEMO", "accounting_entity": "?", "location": "?", "document_type": "SalesOrder",
            "document_id": "?", "variation_id": "?", "message_id": "API-1"}
    try:
        order = xmlmsg.parse(body)
        said.update(accounting_entity=order.accounting_entity, location=order.location,
                    document_id=order.document_id, variation_id=str(order.variation), tenant=order.tenant or "DEMO")
    except xmlmsg.Broken:
        pass
    for name in said:
        value = request.headers.get("x-" + name.replace("_", "-"))
        if value:
            said[name] = value[:80]
    return said


def _verdict_of(body, headers, factor):
    conn = night.post_night(factor)
    delivery = {**headers, "received_at": "2027-01-04T09:00:00Z", "body": body}
    row = engine.deliver(conn, delivery)
    confirm = conn.execute("SELECT body FROM outbox WHERE inbox_id = ?", (row["id"],)).fetchone()
    return {"state": row["state"], "reason": row["reason"], "detail": row["detail"], "waits_for": row["waits_for"],
            "confirm_bod": confirm["body"] if confirm else None}


@app.post("/api/messages")
async def message(request: Request, rule: Rule = "none"):
    body = b""
    async for chunk in request.stream():
        body += chunk
        if len(body) > xmlmsg.MAX_BYTES:
            raise HTTPException(413, "The file is over 200 KB.")
    if not body:
        raise HTTPException(422, "Send one SyncSalesOrder XML file as the request body.")
    return JSONResponse(_verdict_of(body, _headers(request, body), FACTORS[rule]))
