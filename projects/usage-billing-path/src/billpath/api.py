import asyncio
import contextlib
import re
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from .core import PERIOD_DAYS, Billing

billing: Billing = None


@contextlib.asynccontextmanager
async def lifespan(app):
    global billing
    billing = Billing()
    billing.reset()

    async def consume():
        while True:
            await asyncio.sleep(0.5)
            await asyncio.to_thread(billing.drain)

    task = asyncio.create_task(consume())
    yield
    task.cancel()


app = FastAPI(title="Usage billing path", lifespan=lifespan)


@app.exception_handler(ValueError)
def bad_value(request: Request, exc: ValueError):
    return JSONResponse({"detail": str(exc)}, status_code=422)


class Call(BaseModel):
    account: str
    team: str
    product: str
    quantity: int = Field(ge=1, le=2_000_000)
    request_id: str | None = Field(default=None, max_length=40, pattern=r"^[A-Za-z0-9_-]+$")


class Product(BaseModel):
    name: str = Field(min_length=3, max_length=40)
    unit: str = Field(min_length=1, max_length=20)
    unit_size: int = Field(ge=1, le=10_000_000)
    price_dollars: float = Field(ge=0, le=10)
    increment: int = Field(ge=1, le=10_000)
    minimum: int = Field(ge=0, le=10_000)
    accounts: list[str]


class TopUp(BaseModel):
    account: str
    dollars: int = Field(ge=1, le=1000)
    notice: str = Field(default="twice", pattern="^(twice|lost)$")


@app.get("/health")
def health():
    billing.q("SELECT 1")
    billing.r.ping()
    return {"ok": True}


@app.get("/")
def page():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/api/state")
def state():
    billing.drain()
    teams = billing.q("SELECT account_id, team, cap_micros FROM teams ORDER BY account_id, team DESC")
    for t in teams:
        t["spent_micros"] = int(billing.r.hget(f"bp:team:{t['account_id']}:{t['team']}", "spent"))
    return {
        "accounts": billing.q("SELECT id, name, plan, rate_per_second FROM accounts ORDER BY id"),
        "teams": teams,
        "products": billing.q("SELECT * FROM products ORDER BY name"),
        "decisions": billing.log,
        "audit": billing.q("SELECT entry FROM audit ORDER BY id DESC LIMIT 8"),
        "period_days": PERIOD_DAYS,
    }


@app.post("/v1/requests")
def request_usage(call: Call):
    """The check in front of every API call. 200 runs, 402 no funds, 403 not in plan, 429 too fast."""
    decision = billing.gate(call.account, call.team, call.product, call.quantity, call.request_id)
    return JSONResponse(decision, status_code=decision["status"])


@app.post("/api/burst")
def burst(call: Call):
    return [billing.gate(call.account, call.team, call.product, call.quantity) for _ in range(20)]


@app.post("/api/products", status_code=201)
def launch(p: Product):
    slug = re.sub(r"[^a-z0-9]+", "-", p.name.lower()).strip("-")
    if not slug:
        raise HTTPException(422, "The name needs letters or digits")
    billing.launch((slug, p.name, p.unit, p.unit_size, round(p.price_dollars * 1_000_000), p.increment, p.minimum),
                   p.accounts)
    return {"id": slug}


@app.get("/api/invoices/{account}")
def invoice(account: str):
    return billing.invoice(account)


@app.post("/api/top-ups")
def top_up(t: TopUp):
    return {"payment_id": billing.top_up(t.account, t.dollars * 1_000_000, deliver=2 if t.notice == "twice" else 0)}


@app.post("/api/faults/redeliver")
def redeliver():
    return {"redelivered": billing.redeliver()}


@app.post("/api/faults/lose-event")
def lose_event():
    return billing.lose_event() or {}


@app.get("/api/reconciliation")
def reconciliation():
    return billing.reconcile()


@app.post("/api/reconciliation/repair")
def repair():
    return {"repaired": billing.repair()}


@app.post("/api/reset")
def reset():
    billing.reset()
    return {"ok": True}
