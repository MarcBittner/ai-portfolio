"""FastAPI app: booking and deposits, webhook chaos and reconciliation, payout risk. Synthetic data,
in-memory, resettable (POST /api/reset). No secrets: the webhook key is a published demo constant."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, Header, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

from pocketsuite_demo import __version__, recon, risk
from pocketsuite_demo.engine import (
    CANCEL_WINDOW_H,
    DEMO_NOW,
    DEPOSIT_PCT,
    DISPUTE_FEE,
    SERVICES,
    Engine,
    EngineError,
    iso,
)

STATIC = Path(__file__).parent / "static"
engine = Engine()
app = FastAPI(title="pocketsuite-demo", version=__version__,
              description="Deposit to payout for a solo pro, with money that never double-posts.")


@app.exception_handler(EngineError)
def _engine_error(_: Request, exc: EngineError) -> JSONResponse:
    return JSONResponse({"error": exc.code, "detail": exc.detail}, status_code=exc.status)


class BookingIn(BaseModel):
    client_id: int
    service: str
    start: str


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "now": iso(DEMO_NOW),
            "appointments": engine.row("SELECT COUNT(*) n FROM appointments")["n"],
            "payments": engine.row("SELECT COUNT(*) n FROM payments")["n"]}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.post("/api/reset")
def reset() -> dict:
    engine.reset()
    return {"ok": True}


@app.get("/api/overview")
def overview() -> dict:
    return {
        "now": iso(DEMO_NOW),
        "policy": {"deposit_pct": DEPOSIT_PCT, "cancel_window_hours": CANCEL_WINDOW_H,
                   "dispute_fee_cents": DISPUTE_FEE},
        "services": [{"key": k, "label": v[0], "price_cents": v[1], "deposit_cents": v[1] * DEPOSIT_PCT // 100}
                     for k, v in SERVICES.items()],
        "merchants": engine.rows("SELECT * FROM merchants"),
        "clients": engine.rows("SELECT * FROM clients WHERE merchant_id=1"),
        "counts": {t: engine.row(f"SELECT COUNT(*) n FROM {t}")["n"]
                   for t in ("clients", "appointments", "payments")},
        "balances": engine.balances(),
        "trial_balance": engine.trial_balance(),
    }


@app.get("/api/appointments")
def appointments(merchant_id: int = 1, status: str | None = None) -> dict:
    sql = ("SELECT a.*, c.name client, c.pet, p.status payment_status, p.processor_ref "
           "FROM appointments a JOIN clients c ON c.id=a.client_id "
           "LEFT JOIN payments p ON p.appointment_id=a.id WHERE a.merchant_id=?")
    args: list = [merchant_id]
    if status:
        sql += " AND a.status=?"
        args.append(status)
    sql += " ORDER BY a.start_ts DESC"
    rows = engine.rows(sql, *args)
    for r in rows:
        r["service_label"] = SERVICES[r["service"]][0]
    return {"appointments": rows}


@app.post("/api/bookings", status_code=201)
def book(b: BookingIn) -> dict:
    return engine.book(b.client_id, b.service, b.start)


@app.post("/api/appointments/{appt_id}/pay")
def pay(appt_id: int, idempotency_key: str | None = Header(default=None)) -> JSONResponse:
    code, body = engine.pay_deposit(appt_id, idempotency_key or "")
    return JSONResponse(body, status_code=code)


@app.post("/api/appointments/{appt_id}/cancel")
def cancel(appt_id: int) -> dict:
    return engine.cancel(appt_id)


@app.post("/api/appointments/{appt_id}/complete")
def complete(appt_id: int) -> dict:
    return engine.complete(appt_id)


@app.get("/api/payments")
def payments(merchant_id: int | None = None) -> dict:
    sql = ("SELECT p.*, c.name client, c.pet FROM payments p JOIN appointments a ON a.id=p.appointment_id "
           "JOIN clients c ON c.id=a.client_id")
    if merchant_id:
        return {"payments": engine.rows(sql + " WHERE p.merchant_id=? ORDER BY p.id", merchant_id)}
    return {"payments": engine.rows(sql + " ORDER BY p.id")}


@app.post("/api/webhooks/processor")
async def webhook(request: Request, x_pocketsuite_signature: str | None = Header(default=None)) -> dict:
    return engine.deliver_raw(await request.body(), x_pocketsuite_signature or "")


@app.post("/api/chaos/{scenario}")
def chaos(scenario: str) -> dict:
    return engine.chaos(scenario)


@app.get("/api/scenarios")
def scenarios() -> dict:
    return {"scenarios": engine.SCENARIOS}


@app.get("/api/deliveries")
def deliveries(limit: int = 60) -> dict:
    return {"deliveries": engine.deliveries(min(limit, 300))}


@app.get("/api/ledger")
def ledger(limit: int = 80) -> dict:
    return {"journal": engine.journal(min(limit, 300)), "balances": engine.balances(),
            "trial_balance": engine.trial_balance()}


@app.get("/api/reconcile")
def reconcile() -> dict:
    return recon.reconcile(engine)


@app.post("/api/reconcile/repair")
def repair() -> dict:
    return recon.repair(engine)


@app.post("/api/reconcile/late-webhook/{ref}")
def late_webhook(ref: str) -> dict:
    return recon.late_webhook(engine, ref)


@app.get("/api/merchants/{merchant_id}/risk")
def merchant_risk(merchant_id: int, whatif_disputes: int | None = None,
                  whatif_charges_24h: int | None = None, whatif_refunds: int | None = None) -> dict:
    return risk.assess(engine, merchant_id, whatif={
        "disputes": whatif_disputes, "charges_24h": whatif_charges_24h, "refunds": whatif_refunds})


@app.post("/api/merchants/{merchant_id}/payout")
def merchant_payout(merchant_id: int) -> dict:
    return risk.payout(engine, merchant_id)


@app.post("/api/reminders/run")
def reminders_run() -> dict:
    return {**engine.run_reminders(), "log": engine.sms_log()}


@app.get("/api/reminders")
def reminders() -> dict:
    return {"log": engine.sms_log()}
