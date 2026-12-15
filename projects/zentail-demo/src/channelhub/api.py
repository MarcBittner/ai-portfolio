from __future__ import annotations

import os
import secrets
import threading
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from channelhub import adapters, config, db, fixes, jobs, metrics, orders, platform_gen, seed

COOKIE = "zsid"
ROOT = Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web" / "dist"))
_seed_lock = threading.Lock()


@asynccontextmanager
async def lifespan(_: FastAPI):
    db.init_schema()
    db.wipe_all()
    worker = None
    if config.worker_enabled():
        worker = jobs.Worker()
        worker.start()
    yield
    if worker is not None:
        worker.stop()
    db.close()


app = FastAPI(title="Channel publish pipeline (synthetic demo)", lifespan=lifespan)
app.add_middleware(GZipMiddleware, minimum_size=500)


def _new_session(sid: str) -> None:
    with _seed_lock, db.pool().connection() as conn:
        conn.execute(
            "DELETE FROM sessions WHERE last_seen < now() - make_interval(mins => %s)",
            (config.SESSION_TTL_MINUTES,),
        )
        over = conn.execute("SELECT count(*) AS n FROM sessions").fetchone()["n"] - config.MAX_SESSIONS
        if over >= 0:
            conn.execute(
                "DELETE FROM sessions WHERE sid IN (SELECT sid FROM sessions ORDER BY last_seen LIMIT %s)",
                (over + 20,),
            )
        created = conn.execute(
            "INSERT INTO sessions (sid) VALUES (%s) ON CONFLICT DO NOTHING RETURNING sid", (sid,)
        ).fetchone()
        if created is not None:
            seed.seed_session(conn, sid)


def session(request: Request, response: Response) -> str:
    sid = request.cookies.get(COOKIE) or request.headers.get("x-demo-session") or ""
    if not (8 <= len(sid) <= 64 and sid.replace("-", "").isalnum()):
        sid = secrets.token_hex(12)
    with db.pool().connection() as conn:
        touched = conn.execute(
            "UPDATE sessions SET last_seen = now() WHERE sid=%s RETURNING sid", (sid,)
        ).fetchone()
    if touched is None:
        try:
            _new_session(sid)
        except adapters.AdaptersDown as exc:
            raise HTTPException(503, str(exc)) from exc
    response.set_cookie(COOKIE, sid, httponly=True, samesite="lax", max_age=7200)
    return sid


class ProductEdit(BaseModel):
    title: str | None = Field(default=None, max_length=200)
    price_cents: int | None = Field(default=None, ge=0, le=10_000_000)
    qty: int | None = Field(default=None, ge=0, le=1_000_000)
    brand: str | None = Field(default=None, max_length=80)
    weight_g: int | None = Field(default=None, ge=0, le=1_000_000)
    color: str | None = Field(default=None, max_length=40)
    material: str | None = Field(default=None, max_length=40)
    upc: str | None = Field(default=None, max_length=14)


class FixBody(BaseModel):
    fix: dict[str, Any]


class WebhookSend(BaseModel):
    channel: str
    sku: str
    qty: int = Field(default=1, ge=1, le=50)
    mode: str = Field(default="new", pattern="^(new|duplicate|bad_signature)$")


class DriftSim(BaseModel):
    channel: str
    sku: str
    delta_qty: int = Field(ge=-100, le=100)


def _wait(sid: str, wait: bool) -> None:
    if wait:
        jobs.drain(sid)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/about")
def about() -> dict[str, Any]:
    return {
        "company": "Zentail",
        "synthetic": "Every product, price, order and marketplace on this page is invented.",
        "ai": (
            "AI is used in one place: proposing a fix for a failed listing, and only when you ask "
            "for a model proposal. Fan-out, field mapping, validation, rate limits, the oversell "
            "guard, drift repair and webhook handling are tested code."
        ),
        "webhook_secret": config.webhook_secret(),
        "model_available": config.gateway_url() is not None,
    }


@app.get("/api/channels")
def channels(sid: str = Depends(session)) -> dict[str, Any]:
    return adapters.info()


@app.get("/api/products")
def list_products(sid: str = Depends(session)) -> dict[str, Any]:
    with db.pool().connection() as conn:
        prods = conn.execute("SELECT * FROM products WHERE sid=%s ORDER BY sku", (sid,)).fetchall()
        lst = conn.execute(
            """SELECT l.sku, l.channel, l.status, l.error, l.channel_qty, l.channel_price_cents,
                      (SELECT max(j.id) FROM jobs j WHERE j.sid=l.sid AND j.sku=l.sku
                       AND j.channel=l.channel AND j.status='error') AS job_id
               FROM listings l WHERE l.sid=%s""",
            (sid,),
        ).fetchall()
        busy = conn.execute(
            """SELECT sku, channel FROM jobs WHERE sid=%s AND status IN ('queued','running')""",
            (sid,),
        ).fetchall()
    by_sku: dict[str, dict[str, Any]] = {}
    for row in lst:
        by_sku.setdefault(row["sku"], {})[row["channel"]] = row
    busy_set = {(b["sku"], b["channel"]) for b in busy}
    for p in prods:
        p["listings"] = by_sku.get(p["sku"], {})
        for ch, row in p["listings"].items():
            row["publishing"] = (p["sku"], ch) in busy_set
    return {"products": prods, "channels": adapters.info()["channels"]}


@app.patch("/api/products/{sku}")
def edit_product(
    sku: str, body: ProductEdit, wait: bool = Query(False), sid: str = Depends(session)
) -> dict[str, Any]:
    changes = body.model_dump(exclude_none=True)
    if not changes:
        raise HTTPException(422, "nothing to change")
    sets = ", ".join(f"{k} = %({k})s" for k in changes)
    with db.pool().connection() as conn:
        row = conn.execute(
            f"UPDATE products SET {sets}, version = version + 1 WHERE sid=%(sid)s AND sku=%(sku)s RETURNING *",  # noqa: S608
            {**changes, "sid": sid, "sku": sku},
        ).fetchone()
        if row is None:
            raise HTTPException(404, "unknown sku")
        queued = jobs.enqueue(conn, sid, sku)
        db.audit(conn, sid, "edit", f"{sku} edited: {', '.join(changes)}")
    _wait(sid, wait)
    return {"sku": sku, "queued": queued, "product": row}


@app.post("/api/publish-all")
def publish_all(wait: bool = Query(False), sid: str = Depends(session)) -> dict[str, Any]:
    queued = 0
    with db.pool().connection() as conn:
        skus = [r["sku"] for r in conn.execute("SELECT sku FROM products WHERE sid=%s", (sid,))]
        for sku in skus:
            queued += jobs.enqueue(conn, sid, sku)
        db.audit(conn, sid, "publish-all", f"queued {queued} publish jobs")
    _wait(sid, wait)
    return {"queued": queued}


@app.get("/api/queue")
def queue(sid: str = Depends(session)) -> dict[str, Any]:
    return metrics.queue_view(sid)


@app.post("/api/jobs/{job_id}/suggest")
def suggest(job_id: int, model: bool = Query(False), sid: str = Depends(session)) -> dict[str, Any]:
    try:
        return fixes.suggest(sid, job_id, use_model=model)
    except KeyError as exc:
        raise HTTPException(404, "unknown job") from exc
    except fixes.NotFixable as exc:
        raise HTTPException(409, str(exc)) from exc


@app.post("/api/jobs/{job_id}/fix")
def apply_fix(
    job_id: int, body: FixBody, wait: bool = Query(False), sid: str = Depends(session)
) -> Any:
    try:
        out = fixes.apply_fix(sid, job_id, body.fix)
    except KeyError as exc:
        raise HTTPException(404, "unknown job") from exc
    except fixes.NotFixable as exc:
        raise HTTPException(409, str(exc)) from exc
    except fixes.FixRejected as exc:
        return JSONResponse(
            {"rejected": True, "issues": exc.issues, "message": "the channel's rules refuse this fix"},
            status_code=422,
        )
    _wait(sid, wait)
    return out


@app.post("/api/jobs/{job_id}/retry")
def retry_job(job_id: int, wait: bool = Query(False), sid: str = Depends(session)) -> dict[str, Any]:
    try:
        out = fixes.retry(sid, job_id)
    except KeyError as exc:
        raise HTTPException(404, "unknown job") from exc
    except fixes.NotFixable as exc:
        raise HTTPException(409, str(exc)) from exc
    _wait(sid, wait)
    return out


@app.get("/api/inventory")
def inventory(sid: str = Depends(session)) -> dict[str, Any]:
    return orders.inventory_view(sid)


@app.post("/api/orders/burst")
def burst(wait: bool = Query(False), sid: str = Depends(session)) -> dict[str, Any]:
    out = orders.run_burst(sid)
    _wait(sid, wait)
    return out


@app.post("/api/webhooks/send")
def webhook_send(body: WebhookSend, wait: bool = Query(False), sid: str = Depends(session)) -> Any:
    if body.channel not in adapters.channel_ids():
        raise HTTPException(404, "unknown channel")
    out = orders.send_webhook(sid, body.channel, body.sku, body.qty, body.mode)
    _wait(sid, wait)
    return out


@app.post("/api/webhooks/orders/{channel}")
async def webhook_receive(channel: str, request: Request, sid: str = Depends(session)) -> Any:
    raw = await request.body()
    try:
        return orders.receive_webhook(sid, channel, raw, request.headers.get("x-signature", ""))
    except orders.BadSignature:
        return JSONResponse({"status": "refused", "reason": "signature does not match"}, 401)
    except (KeyError, ValueError) as exc:
        raise HTTPException(422, "malformed order event") from exc


@app.get("/api/drift")
def drift(sid: str = Depends(session)) -> dict[str, Any]:
    return {"drifted": orders.detect_drift(sid)}


@app.post("/api/drift/simulate")
def drift_simulate(body: DriftSim, sid: str = Depends(session)) -> dict[str, Any]:
    orders.simulate_drift(sid, body.channel, body.sku, body.delta_qty)
    return {"drifted": orders.detect_drift(sid)}


@app.post("/api/drift/repair")
def drift_repair(wait: bool = Query(False), sid: str = Depends(session)) -> dict[str, Any]:
    n = orders.repair_drift(sid)
    _wait(sid, wait)
    return {"repaired": n, "drifted": orders.detect_drift(sid) if wait else None}


@app.get("/api/platform")
def platform(sid: str = Depends(session)) -> dict[str, Any]:
    bundle = platform_gen.channel_worker_bundle()
    return {**bundle, "metrics": metrics.queue_view(sid)}


@app.post("/api/reset")
def reset(response: Response, sid: str = Depends(session)) -> dict[str, str]:
    with db.pool().connection() as conn:
        conn.execute("DELETE FROM sessions WHERE sid=%s", (sid,))
    new_sid = secrets.token_hex(12)
    _new_session(new_sid)
    response.set_cookie(COOKIE, new_sid, httponly=True, samesite="lax", max_age=7200)
    return {"status": "reset"}


_PLACEHOLDER = (
    "<!doctype html><title>Channel publish pipeline</title>"
    "<p>The front end is not built. Run <code>npm ci &amp;&amp; npm run build</code> in web/.</p>"
)

if (ROOT / "assets").is_dir():
    app.mount("/assets", StaticFiles(directory=ROOT / "assets"), name="assets")


@app.get("/", include_in_schema=False)
def index() -> Response:
    page = ROOT / "index.html"
    if page.is_file():
        return FileResponse(page, headers={"cache-control": "no-cache"})
    return HTMLResponse(_PLACEHOLDER)
