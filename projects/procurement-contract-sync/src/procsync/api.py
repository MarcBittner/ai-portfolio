import os
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import db, erp, pipeline, rules, seed
from .connectors.mapping import SOURCES, MappingError

app = FastAPI(title="Procurement to contract sync")
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))


class Delivery(BaseModel):
    source: str
    payload: dict
    erp_mode: str = "ok"


class Resolution(BaseModel):
    action: str


def tenant(x_api_key: str = Header(default="")) -> dict:
    with db.connect() as c:
        row = c.execute("SELECT id, name, overrides FROM tenants WHERE api_key=%s", (x_api_key,)).fetchone()
    if not row:
        raise HTTPException(401, "Unknown API key")
    return row


Customer = Annotated[dict, Depends(tenant)]


@app.exception_handler(MappingError)
def bad_message(_, exc: MappingError):
    return JSONResponse({"detail": f"Message rejected: {exc}."}, status_code=422)


@app.exception_handler(pipeline.Conflict)
def conflict(_, exc: pipeline.Conflict):
    return JSONResponse({"detail": str(exc)}, status_code=409)


@app.exception_handler(pipeline.NotFound)
def not_found(_, exc: pipeline.NotFound):
    return JSONResponse({"detail": str(exc)}, status_code=404)


@app.get("/health")
def health() -> dict:
    with db.connect() as c:
        c.execute("SELECT 1 FROM tenants")
    return {"status": "ok"}


@app.get("/api/meta")
def meta() -> dict:
    # The keys are public on purpose: the data is invented and the screen switches customers with them.
    return {"customers": [{"id": tid, "name": t["name"], "api_key": t["api_key"], "overrides": t["overrides"],
                           "samples": seed.samples(tid)} for tid, t in seed.TENANTS.items()],
            "sources": {k: v["label"] for k, v in SOURCES.items()}, "erp_modes": erp.MODES}


def order_rows(c, order_id: int | None = None) -> list[dict]:
    where = "WHERE o.id = %s" if order_id is not None else ""
    orders = c.execute(f"SELECT * FROM orders o {where} ORDER BY o.id DESC",
                       (order_id,) if order_id is not None else ()).fetchall()
    for o in orders:
        o["lines"] = c.execute("SELECT line_no, description, amount::float, contract_ref FROM order_lines "
                               "WHERE order_id=%s ORDER BY line_no", (o["id"],)).fetchall()
        o["events"] = c.execute("SELECT step, detail FROM events WHERE order_id=%s ORDER BY id", (o["id"],)).fetchall()
        o["total"] = sum(line["amount"] for line in o["lines"])
        o["next_steps"] = ([rules.RUNBOOK[i["code"]] for i in o["issues"]] if o["status"] == "held" else
                           [rules.RUNBOOK["waiting_retry"]] if o["status"] == "waiting_retry" else [])
        o["can_approve"] = o["status"] == "held" and all(i["code"] in rules.WAIVABLE for i in o["issues"])
        o["approve_label"] = " and ".join(dict.fromkeys(rules.WAIVABLE.get(i["code"], "") for i in o["issues"]))
    return orders


@app.get("/api/state")
def state(t: Customer) -> dict:
    with db.tenant(t["id"]) as c:
        contracts = c.execute(
            """SELECT k.ref, k.title, k.ceiling::float AS limit, k.terms_days, k.ends, s.name AS supplier,
                 COALESCE(sum(l.amount) FILTER (WHERE o.status IN ('posted','waiting_retry')), 0)::float AS committed,
                 COALESCE(array_agg(DISTINCT o.external_id) FILTER (WHERE o.status IN ('posted','waiting_retry')),
                          '{}') AS orders
               FROM contracts k JOIN suppliers s ON s.id = k.supplier_id
               LEFT JOIN order_lines l ON l.contract_ref = k.ref LEFT JOIN orders o ON o.id = l.order_id
               GROUP BY k.tenant_id, k.ref, s.name ORDER BY k.ref""").fetchall()
        suppliers = c.execute(
            """SELECT s.name, s.tax_id, array_agg(upper(i.source) || ' ' || i.ref ORDER BY i.source, i.ref) AS ids
               FROM suppliers s JOIN supplier_ids i ON i.supplier_id = s.id GROUP BY s.id ORDER BY s.name""").fetchall()
        documents = c.execute("SELECT count(*) AS n FROM erp_documents").fetchone()["n"]
        return {"orders": order_rows(c), "contracts": contracts, "suppliers": suppliers, "erp_documents": documents}


@app.get("/api/orders/{order_id}")
def get_order(order_id: int, t: Customer) -> dict:
    with db.tenant(t["id"]) as c:
        rows = order_rows(c, order_id)
    if not rows:
        raise HTTPException(404, "No such order")
    return rows[0]


@app.post("/api/deliveries")
def deliveries(d: Delivery, t: Customer) -> dict:
    if d.erp_mode not in erp.MODES:
        raise HTTPException(422, "Unknown ERP mode")
    return pipeline.deliver(t, d.source, d.payload, d.erp_mode)


@app.post("/api/orders/{order_id}/retry")
def retry(order_id: int, t: Customer) -> dict:
    return {"outcome": pipeline.retry(t["id"], order_id), "order_id": order_id}


@app.post("/api/orders/{order_id}/resolve")
def resolve(order_id: int, r: Resolution, t: Customer) -> dict:
    if r.action not in ("approve", "reject"):
        raise HTTPException(422, "Action must be approve or reject")
    return {"outcome": pipeline.resolve(t["id"], order_id, r.action), "order_id": order_id}


@app.post("/api/reset")
def reset(t: Customer) -> dict:
    seed.reset()
    return {"status": "reset"}


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
