import asyncio
import json
import os
import threading
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import psycopg
from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse, PlainTextResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import ai, db, rules, schedule, stripe_sim

app = FastAPI(title="Booking, payments and messages for solo service pros")
CARDS = {
    "on_file": {"label": "Card on file", "new": False, "zip_ok": True, "declines": 0},
    "new_zip": {"label": "New card, different ZIP", "new": True, "zip_ok": False, "declines": 0},
    "testing": {"label": "Card that failed 3 times today", "new": True, "zip_ok": False, "declines": 3},
}
version = 0
new_day = threading.Lock()


@app.middleware("http")
async def bump(request: Request, call_next):
    global version
    response = await call_next(request)
    if request.method == "POST" and response.status_code < 300:
        version += 1
    return response


@app.get("/health")
def health():
    with db.connect() as c:
        c.execute("SELECT 1")
    return {"ok": True}


@app.get("/api/stream")
async def stream(request: Request):
    """Tells open screens that something changed, so a message shows up without a reload."""
    async def events():
        seen, idle = version, 0
        yield "retry: 3000\n\n"
        while not await request.is_disconnected() and idle < 600:
            await asyncio.sleep(1)
            idle += 1
            if version != seen:
                seen, idle = version, 0
                yield f"data: {seen}\n\n"
    return StreamingResponse(events(), media_type="text/event-stream", headers={"cache-control": "no-cache"})


@app.post("/api/reset")
def reset():
    db.reset()
    return {"ok": True}


APPOINTMENTS = """SELECT a.*, c.name AS client, c.pet, s.name AS service, t.name AS staff, r.name AS resource,
  p.id AS payment_id, p.status AS payment
  FROM appointment a JOIN client c ON c.id = a.client_id JOIN service s ON s.id = a.service_id
  JOIN staff t ON t.id = a.staff_id JOIN resource r ON r.id = a.resource_id
  LEFT JOIN payment p ON p.appointment_id = a.id AND p.status IN ('paid', 'held', 'refunded')"""


def totals(c) -> dict:
    rows = c.execute("SELECT account, -sum(cents) AS n FROM ledger WHERE account <> 'card' GROUP BY account").fetchall()
    out = {"you": 0, "held": 0, "fee": 0, "advance": 0} | {r["account"]: r["n"] for r in rows}
    out["balanced"] = c.execute("SELECT coalesce(sum(cents), 0) = 0 AS ok FROM ledger").fetchone()["ok"]
    return out


@app.get("/api/home")
def home():
    today = date.today()
    with new_day:
        if db.seeded_on != today:
            db.reset()
    with db.connect() as c:
        appts = c.execute(APPOINTMENTS + " WHERE a.status <> 'cancelled' AND a.starts >= %s ORDER BY a.starts",
                          (db.at(today, 0),)).fetchall()
        payments = c.execute(
            "SELECT p.*, c.name AS client FROM payment p JOIN client c ON c.id = p.client_id "
            "WHERE p.appointment_id IS NOT NULL ORDER BY p.id DESC LIMIT 12").fetchall()
        clients = c.execute("SELECT * FROM client ORDER BY id").fetchall()
        services = c.execute("SELECT * FROM service ORDER BY id").fetchall()
        waiting = c.execute("SELECT count(*) AS n FROM (SELECT DISTINCT ON (client_id) sender FROM message "
                            "ORDER BY client_id, id DESC) x WHERE sender = 'client'").fetchone()["n"]
        money = totals(c)
    for p in payments:
        p["card_label"] = CARDS.get(p["card"], CARDS["on_file"])["label"]
    todays = [a for a in appts if a["starts"].date() == today]
    return {"today": today, "today_label": f"{today:%A, %B} {today.day}",
            "to_collect": sum(a["cents"] for a in todays if not a["payment"]),
            "needs_look": sum(1 for p in payments if p["status"] == "held"), "waiting": waiting,
            "appointments": [a | {"label": rules.when(a["starts"])} for a in appts],
            "payments": payments, "clients": clients, "services": services, "money": money,
            "cards": {k: v["label"] for k, v in CARDS.items()}}


@app.get("/api/slots")
def slots(service_id: int, day: date, client_id: int):
    if day < date.today():
        return []
    with db.connect() as c:
        return schedule.open_slots(c, service_id, day, client_id)


class Booking(BaseModel):
    client_id: int
    service_id: int
    starts: datetime
    every_weeks: int = Field(0, ge=0, le=8)
    times: int = Field(1, ge=1, le=8)


def insert(c, b: Booking, s: dict, series: int | None) -> int:
    return c.execute(
        "INSERT INTO appointment (client_id, service_id, staff_id, resource_id, starts, ends, cents, series) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s) RETURNING id",
        (b.client_id, b.service_id, s["staff_id"], s["resource_id"], s["starts"], s["ends"], s["cents"],
         series)).fetchone()["id"]


@app.post("/api/appointments")
def book(b: Booking):
    times = b.times if b.every_weeks else 1
    results, series = [], None
    try:
        with db.connect() as c:
            if not c.execute("SELECT 1 FROM client WHERE id = %s", (b.client_id,)).fetchone():
                raise HTTPException(404, "No such client")
            for i in range(times):
                want = b.starts + timedelta(weeks=b.every_weeks * i)
                found = schedule.open_slots(c, b.service_id, want.date(), b.client_id) if want.date() >= date.today() else []
                slot = schedule.nearest(found, want)
                if i == 0 and (not slot or slot["starts"] != want):
                    raise HTTPException(409, "That time is no longer open. Pick another.")
                if not slot:
                    results.append({"label": rules.when(want), "state": "skipped", "note": "Fully booked that day"})
                    continue
                new = insert(c, b, slot, series)
                if times > 1 and series is None:
                    series = new
                    c.execute("UPDATE appointment SET series = id WHERE id = %s", (new,))
                moved = slot["starts"] != want
                results.append({"label": slot["label"], "state": "moved" if moved else "booked", "cents": slot["cents"],
                                "note": f"Asked for {rules.when(want)}" if moved else ", ".join(slot["why"]),
                                "staff": slot["staff"], "resource": slot["resource"]})
    except psycopg.errors.ExclusionViolation:
        raise HTTPException(409, "Someone just took that time. Pick another.") from None
    return {"series": series, "results": results}


@app.get("/api/series/{series}.ics")
def calendar(series: int):
    with db.connect() as c:
        rows = c.execute(APPOINTMENTS + " WHERE a.series = %s AND a.status <> 'cancelled' ORDER BY a.starts",
                         (series,)).fetchall()
    if not rows:
        raise HTTPException(404, "No such series")
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//solo-pro-booking-desk//EN"]
    for a in rows:
        lines += ["BEGIN:VEVENT", f"UID:appt-{a['id']}@solo-pro-booking-desk",
                  f"DTSTAMP:{datetime.now(UTC):%Y%m%dT%H%M%SZ}", f"DTSTART:{a['starts']:%Y%m%dT%H%M%S}",
                  f"DTEND:{a['ends']:%Y%m%dT%H%M%S}", f"SUMMARY:{a['service']}: {a['pet']} ({a['client']})",
                  "END:VEVENT"]
    lines.append("END:VCALENDAR")
    return PlainTextResponse("\r\n".join(lines) + "\r\n", media_type="text/calendar",
                             headers={"content-disposition": "attachment; filename=appointments.ics"})


def offer_to_waitlist(c, a: dict) -> str:
    """A cancelled time goes to whoever is waiting, once."""
    if not c.execute("SELECT enabled FROM automation WHERE key = 'waitlist'").fetchone()["enabled"]:
        return ""
    who = c.execute("SELECT * FROM client WHERE waitlist AND id <> %s ORDER BY id LIMIT 1", (a["client_id"],)).fetchone()
    if not who or not c.execute("INSERT INTO sent VALUES (%s) ON CONFLICT DO NOTHING RETURNING key",
                                (f"waitlist:{a['id']}",)).fetchone():
        return ""
    say(c, who["id"], "auto", f"Hi {who['name'].split()[0]}, {rules.when(a['starts'])} just opened up. "
                              f"Want it for {who['pet']}?")
    return who["name"]


@app.post("/api/appointments/{appt}/cancel")
def cancel(appt: int):
    with db.connect() as c:
        a = c.execute("SELECT a.* FROM appointment a WHERE id = %s AND status = 'booked' AND NOT EXISTS "
                      "(SELECT 1 FROM payment p WHERE p.appointment_id = a.id AND p.status IN ('paid', 'held')) "
                      "FOR UPDATE", (appt,)).fetchone()
        if not a:
            raise HTTPException(409, "Only an unpaid booking can be cancelled")
        c.execute("UPDATE appointment SET status = 'cancelled' WHERE id = %s", (appt,))
        return {"offered_to": offer_to_waitlist(c, a)}


class Charge(BaseModel):
    card: str = "on_file"
    tip: int = Field(0, ge=0, le=100_000)


def apply_event(c, body: str) -> dict:
    event = json.loads(body)
    new = c.execute("INSERT INTO event (id, payment_id, body) VALUES (%s, %s, %s) ON CONFLICT (id) DO NOTHING "
                    "RETURNING id", (event["id"], event["payment"], body)).fetchone()
    if not new:
        n = c.execute("UPDATE event SET deliveries = deliveries + 1 WHERE id = %s RETURNING deliveries",
                      (event["id"],)).fetchone()["deliveries"]
        return {"applied": False, "deliveries": n}
    p = c.execute("SELECT * FROM payment WHERE id = %s AND status = 'processing' FOR UPDATE",
                  (event["payment"],)).fetchone()
    if p:
        held = p["risk"] >= rules.REVIEW_AT
        c.execute("UPDATE payment SET status = %s WHERE id = %s", ("held" if held else "paid", p["id"]))
        db.post(c, p["id"], p["cents"], held)
        c.execute("UPDATE appointment SET status = 'done' WHERE id = %s", (p["appointment_id"],))
    return {"applied": bool(p), "deliveries": 1}


@app.post("/api/stripe/webhook")
async def webhook(request: Request, stripe_signature: str = Header("")):
    body = (await request.body()).decode()
    if not stripe_sim.verify(body, stripe_signature):
        raise HTTPException(400, "Bad signature")
    try:
        with db.connect() as c:
            return apply_event(c, body)
    except (KeyError, ValueError, psycopg.errors.ForeignKeyViolation):
        raise HTTPException(400, "Unknown event") from None


@app.post("/api/appointments/{appt}/charge")
def charge(appt: int, body: Charge):
    card = CARDS.get(body.card)
    if not card:
        raise HTTPException(422, "Unknown card")
    with db.connect() as c:
        a = c.execute("SELECT * FROM appointment WHERE id = %s AND status <> 'cancelled' FOR UPDATE", (appt,)).fetchone()
        if not a:
            raise HTTPException(404, "No such appointment")
        done = c.execute("SELECT * FROM payment WHERE appointment_id = %s AND status IN ('paid', 'held', 'refunded')",
                         (appt,)).fetchone()
        if done:
            return {"payment": done, "duplicate": True}
        total = a["cents"] + body.tip
        hist = c.execute("SELECT count(*) AS n, coalesce(avg(cents), 0)::int AS typical FROM payment "
                         "WHERE client_id = %s AND status = 'paid'", (a["client_id"],)).fetchone()
        score, decision, reasons = rules.risk(
            card_zip_matches=card["zip_ok"], new_card=card["new"], paid_before=hist["n"], total=total,
            typical=hist["typical"], tip=body.tip, declines_today=card["declines"])
        pid = c.execute(
            "INSERT INTO payment (appointment_id, client_id, cents, tip, card, status, risk, reasons) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s) RETURNING id",
            (appt, a["client_id"], total, body.tip, body.card,
             "blocked" if decision == "block" else "processing", score, reasons)).fetchone()["id"]
        if decision != "block":
            event = json.dumps({"id": f"evt_demo_{pid}_{int(datetime.now().timestamp())}",
                                "type": "payment_intent.succeeded", "payment": pid, "amount": total})
            apply_event(c, event)
        return {"payment": c.execute("SELECT * FROM payment WHERE id = %s", (pid,)).fetchone(), "duplicate": False}


@app.post("/api/payments/{pid}/redeliver")
def redeliver(pid: int):
    with db.connect() as c:
        e = c.execute("SELECT body FROM event WHERE payment_id = %s", (pid,)).fetchone()
        if not e:
            raise HTTPException(404, "No webhook for that payment")
        before = totals(c)
        out = apply_event(c, e["body"])
        return out | {"unchanged": before == totals(c)}


@app.post("/api/payments/{pid}/{action}")
def review(pid: int, action: str):
    if action not in ("release", "refund"):
        raise HTTPException(404, "Unknown action")
    with db.connect() as c:
        p = c.execute("SELECT * FROM payment WHERE id = %s AND status = 'held' FOR UPDATE", (pid,)).fetchone()
        if not p:
            raise HTTPException(409, "That payment is not waiting for review")
        legs = c.execute("SELECT account, sum(cents) AS n FROM ledger WHERE payment_id = %s GROUP BY account",
                         (pid,)).fetchall()
        if action == "release":
            net = next(x["n"] for x in legs if x["account"] == "held")
            new = [("held", -net), ("you", net)]
        else:
            new = [(x["account"], -x["n"]) for x in legs]
        for account, cents in new:
            c.execute("INSERT INTO ledger (payment_id, account, cents) VALUES (%s, %s, %s)", (pid, account, cents))
        c.execute("UPDATE payment SET status = %s WHERE id = %s", ("paid" if action == "release" else "refunded", pid))
    return {"ok": True}


def offer(c, extra_disputes: int = 0, drop_pct: int = 0) -> dict:
    now = datetime.now()
    h = c.execute(
        "SELECT min(created) AS first, count(*) AS n, count(*) FILTER (WHERE disputed) AS disputes, "
        "coalesce(sum(cents) FILTER (WHERE created > %(a)s), 0) AS last30, "
        "coalesce(sum(cents) FILTER (WHERE created <= %(a)s AND created > %(b)s), 0) AS prior60 "
        "FROM payment WHERE status = 'paid'", {"a": now - timedelta(days=30), "b": now - timedelta(days=90)}).fetchone()
    out = rules.underwrite(months=(now - h["first"]).days // 30, last30=int(h["last30"]) * (100 - drop_pct) // 100,
                           prior60=int(h["prior60"]), payments=h["n"], disputes=h["disputes"] + extra_disputes)
    taken = c.execute("SELECT * FROM advance").fetchone()
    if taken:
        taken["owed"] = taken["cents"] + taken["fee"]
        taken["repaid"] = totals(c)["advance"]
    return out | {"taken": taken}


@app.get("/api/advance")
def advance(extra_disputes: int = 0, drop_pct: int = 0):
    with db.connect() as c:
        return offer(c, max(0, min(extra_disputes, 20)), max(0, min(drop_pct, 90)))


@app.post("/api/advance/accept")
def accept():
    with db.connect() as c:
        o = offer(c)
        if not o["offer"]:
            raise HTTPException(409, "No offer is available")
        if not c.execute("INSERT INTO advance (cents, fee, holdback_pct) VALUES (%s, %s, %s) ON CONFLICT DO NOTHING "
                         "RETURNING id", (o["offer"], o["fee"], o["holdback_pct"])).fetchone():
            raise HTTPException(409, "You already have an advance")
    return {"ok": True}


def say(c, client_id: int, sender: str, body: str) -> None:
    c.execute("INSERT INTO message (client_id, sender, body) VALUES (%s, %s, %s)", (client_id, sender, body))


def next_booking(c, client_id: int) -> dict | None:
    return c.execute(APPOINTMENTS + " WHERE a.client_id = %s AND a.status = 'booked' AND a.starts > %s "
                     "ORDER BY a.starts LIMIT 1", (client_id, db.at(date.today(), 0))).fetchone()


def propose(c, client: dict, text: str) -> dict:
    """The agent reads the message; only the scheduler decides which times exist."""
    today, first, what = date.today(), client["name"].split()[0], rules.intent(text)
    nxt, day = next_booking(c, client["id"]), rules.named_day(text, today)
    out = {"intent": "Not sure", "draft": f"Thanks {first}, I will get back to you shortly.", "action": None,
           "button": "Send reply"}
    if what == "cancel" and nxt:
        out = {"intent": "Wants to cancel", "button": "Cancel booking and send",
               "draft": f"No problem {first}. I cancelled {client['pet']}'s {rules.when(nxt['starts'])} visit.",
               "action": {"kind": "cancel", "appointment_id": nxt["id"]}}
    elif what == "move" and nxt:
        later = "earlier" not in text.lower()
        for n in range(1, 8):
            d = day or nxt["starts"].date() + timedelta(days=n if later else -n)
            if d <= today:
                continue
            slot = schedule.nearest(schedule.open_slots(c, nxt["service_id"], d, client["id"], ignore=nxt["id"]),
                                    db.at(d, nxt["starts"].hour, nxt["starts"].minute))
            if slot:
                out = {"intent": "Wants to move a booking", "button": "Move booking and send",
                       "draft": f"Sure {first}, I can do {slot['label']} instead of {rules.when(nxt['starts'])}. "
                                f"I have moved {client['pet']}.",
                       "action": {"kind": "move", "appointment_id": nxt["id"], "starts": slot["starts"]}}
                break
            day = None
    elif what in ("price", "book"):
        services = c.execute("SELECT * FROM service ORDER BY id").fetchall()
        svc = next((s for s in services if s["name"].lower().split()[0] in text.lower()), services[0])
        found = schedule.open_slots(c, svc["id"], day or today + timedelta(days=1), client["id"])
        cost = f"A {svc['name'].lower()} is {rules.money(found[0]['cents'] if found else svc['cents'])}."
        if found and (day or what == "book"):
            picks = [found[0]] + ([found[-1]] if len(found) > 1 else [])
            times = " or ".join(p["label"] for p in picks)
            out = {"intent": "Asking for a time", "draft": f"Hi {first}! {cost} I have {times}. Which suits {client['pet']}?",
                   "action": None, "button": "Send reply"}
        else:
            out = {"intent": "Asking the price", "draft": f"Hi {first}! {cost} Want me to book {client['pet']} in?",
                   "action": None, "button": "Send reply"}
    return out


def client_or_404(c, client_id: int) -> dict:
    client = c.execute("SELECT * FROM client WHERE id = %s", (client_id,)).fetchone()
    if not client:
        raise HTTPException(404, "No such client")
    return client


@app.get("/api/threads")
def threads():
    with db.connect() as c:
        out = []
        for client in c.execute("SELECT * FROM client ORDER BY id").fetchall():
            msgs = c.execute("SELECT * FROM message WHERE client_id = %s ORDER BY id", (client["id"],)).fetchall()
            if not msgs:
                continue
            last = msgs[-1]
            proposal = propose(c, client, last["body"]) if last["sender"] == "client" else None
            out.append({"client": client, "messages": msgs[-12:], "proposal": proposal, "last": last["id"]})
    return sorted(out, key=lambda t: (t["proposal"] is None, -t["last"]))


class Incoming(BaseModel):
    body: str = Field(min_length=1, max_length=300)


@app.post("/api/threads/{client_id}/incoming")
def incoming(client_id: int, m: Incoming):
    """Stands in for the client's phone."""
    with db.connect() as c:
        client_or_404(c, client_id)
        say(c, client_id, "client", m.body)
    return {"ok": True}


class Reply(BaseModel):
    body: str = Field(min_length=1, max_length=600)
    apply: bool = True


@app.post("/api/threads/{client_id}/reply")
def reply(client_id: int, r: Reply):
    try:
        with db.connect() as c:
            client = client_or_404(c, client_id)
            last = c.execute("SELECT * FROM message WHERE client_id = %s ORDER BY id DESC LIMIT 1 FOR UPDATE",
                             (client_id,)).fetchone()
            if not last or last["sender"] != "client":
                raise HTTPException(409, "Already answered")
            action = propose(c, client, last["body"])["action"] if r.apply else None
            if action and action["kind"] == "cancel":
                a = c.execute("UPDATE appointment SET status = 'cancelled' WHERE id = %s RETURNING *",
                              (action["appointment_id"],)).fetchone()
                offer_to_waitlist(c, a)
            elif action:
                a = c.execute("SELECT * FROM appointment WHERE id = %s", (action["appointment_id"],)).fetchone()
                slot = schedule.nearest(schedule.open_slots(c, a["service_id"], action["starts"].date(), client_id,
                                                            ignore=a["id"]), action["starts"])
                c.execute("UPDATE appointment SET starts = %s, ends = %s, staff_id = %s, resource_id = %s WHERE id = %s",
                          (slot["starts"], slot["ends"], slot["staff_id"], slot["resource_id"], a["id"]))
            say(c, client_id, "pro", r.body)
    except psycopg.errors.ExclusionViolation:
        raise HTTPException(409, "Someone just took that time") from None
    return {"ok": True}


class Draft(BaseModel):
    draft: str = Field(min_length=1, max_length=600)


@app.post("/api/reword")
def reword(d: Draft):
    return ai.reword(d.draft)


AUTOMATIONS = {
    "remind": "The day before a visit, text the client a reminder.",
    "winback": "If a client has not booked in 8 weeks, invite them back.",
    "waitlist": "When someone cancels, offer the time to the waiting list.",
}


def audience(c, key: str) -> list[dict]:
    today = date.today()
    if key == "remind":
        rows = c.execute(APPOINTMENTS + " WHERE a.status = 'booked' AND a.starts >= %s AND a.starts < %s ORDER BY a.starts",
                         (db.at(today + timedelta(days=1), 0), db.at(today + timedelta(days=2), 0))).fetchall()
        out = [{"key": f"remind:{a['id']}:{a['starts']:%Y%m%d}", "client_id": a["client_id"], "client": a["client"],
                "body": f"Reminder: {a['pet']} is booked {rules.when(a['starts'])}. Reply to change it."} for a in rows]
    elif key == "winback":
        rows = c.execute(
            "SELECT c.* FROM client c WHERE EXISTS (SELECT 1 FROM appointment a WHERE a.client_id = c.id) "
            "AND NOT EXISTS (SELECT 1 FROM appointment a WHERE a.client_id = c.id AND a.status <> 'cancelled' "
            "AND a.starts > %s)", (db.at(today - timedelta(weeks=8), 0),)).fetchall()
        out = [{"key": f"winback:{r['id']}", "client_id": r["id"], "client": r["name"],
                "body": f"Hi {r['name'].split()[0]}, it has been a while. Is {r['pet']} due for a groom?"} for r in rows]
    else:
        return []
    sent = {r["key"] for r in c.execute("SELECT key FROM sent").fetchall()}
    return [m for m in out if m["key"] not in sent]


@app.get("/api/automations")
def automations():
    with db.connect() as c:
        on = {r["key"]: r["enabled"] for r in c.execute("SELECT * FROM automation").fetchall()}
        return [{"key": k, "sentence": s, "enabled": on[k], "preview": audience(c, k), "manual": k != "waitlist"}
                for k, s in AUTOMATIONS.items()]


class Toggle(BaseModel):
    enabled: bool


@app.post("/api/automations/{key}")
def toggle(key: str, t: Toggle):
    with db.connect() as c:
        if not c.execute("UPDATE automation SET enabled = %s WHERE key = %s RETURNING key", (t.enabled, key)).fetchone():
            raise HTTPException(404, "No such automation")
    return {"ok": True}


@app.post("/api/automations/{key}/run")
def run(key: str):
    with db.connect() as c:
        row = c.execute("SELECT enabled FROM automation WHERE key = %s", (key,)).fetchone()
        if not row or not row["enabled"]:
            raise HTTPException(409, "Switch it on first")
        n = 0
        for m in audience(c, key):
            if c.execute("INSERT INTO sent VALUES (%s) ON CONFLICT DO NOTHING RETURNING key", (m["key"],)).fetchone():
                say(c, m["client_id"], "auto", m["body"])
                n += 1
    return {"sent": n}


DIST = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
if DIST.is_dir():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")

    @app.get("/")
    def index():
        return FileResponse(DIST / "index.html")
