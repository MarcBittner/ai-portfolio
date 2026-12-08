from __future__ import annotations

import logging
import re
import threading
from datetime import datetime
from pathlib import Path

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import db, deps, evaluate, explain, guard, ledger, llm

log = logging.getLogger("investing")
_SECRET = re.compile(r"(access-sandbox-[\w-]+|Bearer\s+\S+)")
STATIC = Path(__file__).with_name("static")


def redact(text: str) -> str:
    return _SECRET.sub("[redacted]", text)


class ExplainIn(BaseModel):
    month: str
    narrator: str = "model"


class AskIn(BaseModel):
    question: str
    month: str


def create_app(path: str = ":memory:") -> FastAPI:
    app = FastAPI(title="investing-app-ai-explainer")
    conn = db.connect(path)
    db.init(conn)
    lock = threading.Lock()

    def user(authorization: str = Header(default="")) -> dict:
        token = authorization.removeprefix("Bearer ").strip()
        row = conn.execute("SELECT id, name FROM users WHERE api_token=?", (token,)).fetchone()
        if not row:
            raise HTTPException(401, "missing or unknown token")
        return dict(row)

    def valid_month(u: dict, month: str) -> str:
        if month not in ledger.months(conn, u["id"]):
            raise HTTPException(404, "no data for that month")
        return month

    @app.middleware("http")
    async def access_log(request: Request, call_next):
        resp = await call_next(request)
        log.info(redact(f"{request.method} {request.url.path} {resp.status_code} "
                        f"auth={request.headers.get('authorization', '-')}"))
        return resp

    @app.get("/health")
    def health():
        return {"status": "ok", "llm_gateway": llm.configured()}

    @app.get("/")
    def index():
        return FileResponse(STATIC / "index.html")

    @app.get("/api/me")
    def me(u: dict = Depends(user)):
        return {**u, "months": ledger.months(conn, u["id"]), "model_available": llm.configured()}

    @app.get("/api/connections")
    def connections(u: dict = Depends(user)):
        rows = conn.execute("SELECT id, access_token FROM bank_items WHERE user_id=?", (u["id"],))
        hint = {r["id"]: "…" + r["access_token"][-4:] for r in rows}
        return [{**c, "token_hint": hint[c["id"]]} for c in ledger.connections(conn, u["id"])]

    @app.get("/api/figures")
    def figures(month: str, u: dict = Depends(user)):
        f = ledger.month_figures(conn, u["id"], valid_month(u, month))
        return {"figures": f, "facts": explain.facts(f)}

    @app.get("/api/users/{user_id}/transactions")
    def transactions(user_id: int, month: str, u: dict = Depends(user)):
        if user_id != u["id"]:
            db.audit(conn, u["id"], "denied", f"read of user {user_id} transactions")
            raise HTTPException(404, "not found")
        lo, hi = ledger.month_bounds(valid_month(u, month))
        rows = conn.execute(
            "SELECT id, posted_on, kind, category, description, amount_cents, roundup_cents "
            "FROM transactions WHERE user_id=? AND posted_on>=? AND posted_on<? "
            "ORDER BY posted_on, id", (u["id"], lo, hi))
        return [dict(r) for r in rows]

    @app.post("/api/explain")
    def make_explanation(body: ExplainIn, request: Request, u: dict = Depends(user)):
        f = ledger.month_figures(conn, u["id"], valid_month(u, body.month))
        text, source, label = explain.template(f), "template", "Deterministic template."
        if body.narrator == "model":
            if not llm.configured():
                label = "Deterministic template (no model gateway configured)."
            else:
                visitor = request.headers.get("x-forwarded-for", request.client.host)
                try:
                    r = llm.chat(explain.SYSTEM, explain.template(f), visitor)
                    r["text"] = explain.tidy(r["text"])
                    ok, why = explain.validate(r["text"], f)
                    if ok:
                        text, source = r["text"], "model"
                        label = (f"Written by the shared gateway, tier '{r['tier']}'"
                                 f"{': ' + r['label'] if r['label'] else ''}. "
                                 "Every number verified against the ledger.")
                    else:
                        label = (f"The gateway model (tier '{r['tier']}') answered but code "
                                 f"rejected it ({why}); showing the template instead.")
                except llm.GatewayError as e:
                    label = f"Model unavailable ({e}); showing the template instead."
        with lock:
            conn.execute("UPDATE explanations SET status='superseded' "
                         "WHERE user_id=? AND month=? AND status='active'", (u["id"], body.month))
            cur = conn.execute(
                "INSERT INTO explanations (user_id,month,source,label,text,status,created_at) "
                "VALUES (?,?,?,?,?,'active',?)",
                (u["id"], body.month, source, label, text,
                 datetime.now().isoformat(timespec="seconds")))
            conn.commit()
            db.audit(conn, u["id"], "explain", f"{body.month} via {source} (#{cur.lastrowid})")
        return {"id": cur.lastrowid, "source": source, "label": label, "text": text,
                "evidence": explain.facts(f)}

    @app.get("/api/explanations")
    def explanations(month: str, u: dict = Depends(user)):
        rows = conn.execute("SELECT * FROM explanations WHERE user_id=? AND month=? ORDER BY id",
                            (u["id"], month))
        return [dict(r) for r in rows]

    @app.post("/api/explanations/{eid}/reject")
    def reject(eid: int, u: dict = Depends(user)):
        row = conn.execute("SELECT * FROM explanations WHERE id=? AND user_id=?",
                           (eid, u["id"])).fetchone()
        if not row:
            raise HTTPException(404, "not found")
        with lock:
            conn.execute("UPDATE explanations SET status='rejected' WHERE id=?", (eid,))
            prev = conn.execute(
                "SELECT id FROM explanations WHERE user_id=? AND month=? AND status='superseded' "
                "AND id<? ORDER BY id DESC LIMIT 1", (u["id"], row["month"], eid)).fetchone()
            if prev and row["status"] == "active":
                conn.execute("UPDATE explanations SET status='active' WHERE id=?", (prev["id"],))
            conn.commit()
            db.audit(conn, u["id"], "reject",
                     f"#{eid}; restored #{prev['id']}" if prev else f"#{eid}; nothing to restore")
        return {"rejected": eid, "restored": prev["id"] if prev else None}

    @app.post("/api/ask")
    def ask(body: AskIn, u: dict = Depends(user)):
        verdict, key = guard.classify(body.question)
        f = ledger.month_figures(conn, u["id"], valid_month(u, body.month))
        if verdict == "advice":
            db.audit(conn, u["id"], "refused", body.question[:80])
            return {"verdict": verdict, "answer": guard.REFUSAL}
        if verdict == "out_of_scope":
            return {"verdict": verdict, "answer": "I can only answer questions about your "
                    "account activity: deposits, purchases, dividends, fees, round-ups, connections."}
        v = f[key]
        shown = str(v) if key == "stale_connections" else ledger.dollars(v)
        return {"verdict": verdict, "figure": key, "answer":
                f"In {explain.month_name(body.month)}: {shown} {guard.label(key)}."}

    @app.get("/api/db/plans")
    def plans(u: dict = Depends(user)):
        return ledger.explain_plans(conn)

    @app.get("/api/deps")
    def dependencies():
        return deps.status()

    @app.get("/api/eval")
    def eval_report():
        return evaluate.run()

    @app.get("/api/audit")
    def audit_log(u: dict = Depends(user)):
        rows = conn.execute("SELECT at, action, detail FROM audit_log WHERE user_id=? "
                            "ORDER BY id DESC LIMIT 30", (u["id"],))
        return [dict(r) for r in rows]

    return app


app = create_app()
