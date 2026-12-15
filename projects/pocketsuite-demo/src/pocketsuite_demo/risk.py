"""Merchant payout risk: a visible score built from named signals. Code decides hold or release;
the note writer only words the decision and cannot change it."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timedelta

from pocketsuite_demo.engine import DEMO_NOW, Engine, EngineError, iso, parse

HOLD_AT = 50
CHARGED = ("succeeded", "refunded", "disputed")


def _tier(value: float, tiers: list[tuple[float, int]]) -> tuple[int, float | None]:
    for threshold, points in tiers:
        if value >= threshold:
            return points, threshold
    return 0, None


def signals(e: Engine, merchant_id: int, now: datetime = DEMO_NOW) -> dict:
    m = e.row("SELECT * FROM merchants WHERE id=?", merchant_id)
    if not m:
        raise EngineError(404, "unknown_merchant")
    cutoff = iso(now - timedelta(hours=24))
    pays = e.rows("SELECT status, created_ts FROM payments WHERE merchant_id=?", merchant_id)
    charged = [p for p in pays if p["status"] in CHARGED]
    return {
        "charges_24h": sum(1 for p in pays if p["created_ts"] > cutoff),
        "expected_daily": m["expected_daily_charges"],
        "charged": len(charged),
        "disputes": sum(1 for p in charged if p["status"] == "disputed"),
        "refunds": sum(1 for p in charged if p["status"] == "refunded"),
        "age_days": (now - parse(m["signup_day"] + "T00:00")).days,
    }


def score(sig: dict) -> dict:
    n = max(sig["charged"], 1)
    velocity = sig["charges_24h"] / max(sig["expected_daily"], 1)
    dispute_ratio = sig["disputes"] / n
    refund_rate = sig["refunds"] / n
    specs = [
        ("velocity", "Charges in the last 24h vs underwritten daily volume", velocity, "x",
         [(3.0, 40), (2.0, 20)]),
        ("dispute_ratio", "Disputes as a share of settled charges", dispute_ratio, "%",
         [(0.05, 30), (0.01, 15)]),
        ("refund_rate", "Refunds as a share of settled charges", refund_rate, "%",
         [(0.10, 10), (0.05, 5)]),
        ("account_age", "Days since the pro signed up (younger is riskier)", sig["age_days"], "d",
         []),
    ]
    reasons = []
    for key, label, value, unit, tiers in specs:
        if key == "account_age":
            pts = 15 if value < 30 else 5 if value < 90 else 0
            thr = 30 if value < 30 else 90 if value < 90 else None
        else:
            pts, thr = _tier(value, tiers)
        shown = round(value * 100, 1) if unit == "%" else round(value, 2)
        reasons.append({"signal": key, "label": label, "value": shown, "unit": unit,
                        "threshold": thr, "points": pts})
    total = sum(r["points"] for r in reasons)
    return {"score": total, "hold_at": HOLD_AT, "decision": "hold" if total >= HOLD_AT else "release",
            "reasons": reasons}


NoteWriter = Callable[[dict], str]


def template_note(ctx: dict) -> str:
    amt = f"${ctx['amount_cents'] / 100:,.2f}"
    top = [r for r in ctx["reasons"] if r["points"]]
    why = "; ".join(f"{r['label'].split(' vs ')[0].lower()} is {r['value']}{r['unit']}" for r in top) or "all clear"
    if ctx["decision"] == "hold":
        return (f"Hi {ctx['name']}, we are holding your {amt} payout for a quick review ({why}). "
                f"Nothing is wrong with your account. Reply to confirm your recent bookings and we will "
                f"release it, usually within one business day.")
    return f"Hi {ctx['name']}, your {amt} payout is on its way. Score {ctx['score']} is under the {HOLD_AT} hold line."


def assess(e: Engine, merchant_id: int, now: datetime = DEMO_NOW, whatif: dict | None = None,
           writer: NoteWriter = template_note) -> dict:
    with e.lock:
        m = e.row("SELECT * FROM merchants WHERE id=?", merchant_id)
        if not m:
            raise EngineError(404, "unknown_merchant")
        sig = signals(e, merchant_id, now)
        for k, v in (whatif or {}).items():
            if v is not None and k in sig:
                sig[k] = v
        result = score(sig)
        available = max(-e.balances(merchant_id)["pro_earnings"], 0)
        note = writer({"name": m["name"].split()[0], "amount_cents": available, "decision": result["decision"],
                       "score": result["score"], "reasons": result["reasons"]})
        return {"merchant": m, "signals": sig, **result, "available_cents": available, "note": note,
                "note_source": "template; a model may reword this text but never the decision"}


def payout(e: Engine, merchant_id: int, now: datetime = DEMO_NOW) -> dict:
    with e.lock:
        a = assess(e, merchant_id, now)
        day = iso(now)[:10]
        released = e.row("SELECT * FROM payouts WHERE merchant_id=? AND day=? AND status='released'",
                         merchant_id, day)
        if released:
            return {**a, "payout": released, "replayed": True}
        status = "released" if a["decision"] == "release" and a["available_cents"] > 0 else "held"
        if status == "released":
            e.move(merchant_id, "payout", f"po_{merchant_id}_{day}", "payout to the pro's bank",
                   "pro_earnings", "bank_payouts", a["available_cents"], now, "payout")
        cur = e.db.execute("INSERT INTO payouts(merchant_id,day,status,amount_cents,score,note) "
                           "VALUES(?,?,?,?,?,?)",
                           (merchant_id, day, status, a["available_cents"], a["score"], a["note"]))
        e.db.commit()
        row = e.row("SELECT * FROM payouts WHERE id=?", cur.lastrowid)
        return {**a, "payout": row, "replayed": False}
