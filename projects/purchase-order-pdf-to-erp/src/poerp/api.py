"""The web app. Each visitor gets an own set of orders, in the desk and in the ERP."""

import json
import os
import re
import secrets
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .changes import Change, changed_params, item_options, sku_of
from .data import CATALOG, MAILS
from .desk import Desk
from .erpclient import ErpClient, ErpUnavailable
from .pdfgen import make_pdf
from .reader import page_count, render_png
from .testset import RESULTS
from .view import order_view

STATIC = Path(__file__).with_name("static")


class Send(BaseModel):
    mail: str = Field(pattern="^m[1-8]$")
    change: Change | None = None


class Again(BaseModel):
    key: str = Field(max_length=80)


class Decide(BaseModel):
    key: str = Field(max_length=80)
    line: int = Field(ge=1, le=100)
    action: str = Field(max_length=20)


class Down(BaseModel):
    down: bool


def create_app(desk: Desk | None = None) -> FastAPI:
    desk = desk or Desk(os.environ.get("DESK_DB", "/tmp/poerp/desk.db"),
                        ErpClient(os.environ.get("ERP_URL", "http://127.0.0.1:8091")))
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    @app.middleware("http")
    async def visit(request: Request, call_next):
        tenant = request.cookies.get("visit", "")
        fresh = not re.fullmatch(r"[0-9a-f]{32}", tenant)
        request.state.tenant = secrets.token_hex(16) if fresh else tenant
        response = await call_next(request)
        if fresh:
            response.set_cookie("visit", request.state.tenant, httponly=True, samesite="lax")
        return response

    @app.exception_handler(ErpUnavailable)
    def erp_gone(request: Request, error: ErpUnavailable):
        return JSONResponse({"detail": "The ERP stand-in did not answer in time. Try again."}, status_code=424)

    def state(tenant: str, outcome: dict | None = None) -> dict:
        with desk.lock:
            desk.flush(tenant)
            down = desk.erp.is_down(tenant)
            erp = {f"{o['customer']}|{o['po']}": o for o in desk.erp.orders(tenant)}
            orders = [order_view(r, erp.get(r["key"]), down) for r in desk.orders(tenant)]
        return {"erp_down": down, "orders": orders, "outcome": outcome}

    def send(tenant: str, mail: str, params: dict) -> dict:
        try:
            outcome = desk.receive(tenant, mail, params)
        except ValueError as error:
            raise HTTPException(409, str(error)) from error
        return state(tenant, {k: outcome[k] for k in ("outcome", "key", "changes", "mail")})

    def record_of(tenant: str, key: str) -> dict:
        try:
            return desk.order(tenant, key)
        except KeyError:
            raise HTTPException(404, "No such order in this visit. It may have been reset.") from None

    def pdf_page(pdf: bytes, page: int) -> Response:
        if not 1 <= page <= page_count(pdf):
            raise HTTPException(404, "No such page.")
        return Response(render_png(pdf, page), media_type="image/png", headers={"Cache-Control": "private, no-cache"})

    @app.get("/health")
    def health():
        desk.erp.is_down("health")
        return {"ok": True}

    @app.get("/")
    def index():
        return FileResponse(STATIC / "index.html")

    @app.get("/scope")
    def scope():
        return FileResponse(STATIC / "scope.html")

    @app.get("/api/mails")
    def mails():
        return {"mails": [{"id": key, "label": label, "pages": page_count(make_pdf(order)),
                           "lines": [{"item": i, "qty": q, "unit": u, "price": p} for i, q, u, p in order["lines"]],
                           "items": item_options(order["customer"])} for key, (label, order) in MAILS.items()],
                "testset": json.loads(RESULTS.read_text())}

    @app.get("/api/state")
    def get_state(request: Request):
        return state(request.state.tenant)

    @app.post("/api/send")
    def post_send(body: Send, request: Request):
        tenant = request.state.tenant
        if body.change is None:
            return send(tenant, body.mail, MAILS[body.mail][1])
        change = body.change
        with desk.lock:
            standing = {r["doc"]["po"]["text"]: r["doc"]["revision"] for r in desk.orders(tenant) if r["doc"]["po"]}
            try:
                params = changed_params(body.mail, change, standing)
            except ValueError as error:
                raise HTTPException(422, str(error)) from error
            if change.stock_boxes is not None:
                sku = sku_of(body.mail, change.line, change.item)
                if sku is None:
                    raise HTTPException(422, "Nobody knows that item number, so it has no stock to change.")
                desk.erp.set_stock(tenant, sku, change.stock_boxes * CATALOG[sku][1])
            return send(tenant, body.mail, params)

    @app.post("/api/again")
    def again(body: Again, request: Request):
        record = record_of(request.state.tenant, body.key)
        return send(request.state.tenant, record["mail"], record["params"])

    @app.post("/api/decide")
    def decide(body: Decide, request: Request):
        tenant = request.state.tenant
        record_of(tenant, body.key)
        try:
            desk.decide(tenant, body.key, body.line, body.action)
        except ValueError as error:
            raise HTTPException(409, str(error)) from error
        return state(tenant)

    @app.post("/api/erp")
    def erp_switch(body: Down, request: Request):
        desk.erp.set_down(request.state.tenant, body.down)
        return state(request.state.tenant)

    @app.post("/api/reset")
    def reset(request: Request):
        desk.reset(request.state.tenant)
        return state(request.state.tenant)

    @app.get("/api/mail/{mail}/page/{page}")
    def mail_page(mail: str, page: int):
        if mail not in MAILS:
            raise HTTPException(404, "No such mail.")
        return pdf_page(make_pdf(MAILS[mail][1]), page)

    @app.get("/api/order/page/{page}")
    def order_page(page: int, key: str, request: Request):
        return pdf_page(make_pdf(record_of(request.state.tenant, key)["params"]), page)

    @app.get("/api/order/file")
    def order_file(key: str, request: Request):
        return Response(make_pdf(record_of(request.state.tenant, key)["params"]), media_type="application/pdf",
                        headers={"Content-Disposition": 'inline; filename="purchase-order.pdf"'})

    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    return app
