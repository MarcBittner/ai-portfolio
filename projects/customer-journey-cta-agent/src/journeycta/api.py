import json
import threading
from datetime import UTC, date, datetime
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from journeycta import agent, pipeline, sources

app = FastAPI(title="Customer journey CTA agent")
lock = threading.RLock()
state: dict = {}


def reset() -> None:
    with lock:
        state["db"] = pipeline.connect()
        pipeline.load(state["db"], sources.extract())


reset()


class Approve(BaseModel):
    simulate_salesforce_outage: bool = False


class Dismiss(BaseModel):
    reason: str = Field(min_length=3, max_length=200)


def cta_dict(db, row) -> dict:
    cta = dict(row)
    cta["evidence"] = json.loads(cta["evidence"])
    name = db.execute("SELECT name FROM account WHERE id=?", (cta["account_id"],)).fetchone()["name"]
    cta["account"] = name
    cta["payloads"] = agent.payloads(cta, name)
    cta["delivered"] = {r["target"]: r["external_id"] for r in
                        db.execute("SELECT target, external_id FROM delivery WHERE cta_key=?", (cta["key"],))}
    return cta


def find_cta(db, cta_id: int):
    row = db.execute("SELECT * FROM cta WHERE id=?", (cta_id,)).fetchone()
    if not row:
        raise HTTPException(404, "No such Call to Action")
    return row


@app.get("/")
def index():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/overview")
def overview():
    with lock:
        db = state["db"]
        accounts = []
        for a in db.execute("SELECT * FROM account ORDER BY renewal_date"):
            score = db.execute("SELECT body, as_of FROM record WHERE source='success' AND account_id=?",
                               (a["id"],)).fetchone()
            h = json.loads(score["body"]) if score else {}
            cases = [json.loads(r["body"]) for r in db.execute(
                "SELECT body FROM record WHERE source='support' AND account_id=?", (a["id"],))]
            cta = db.execute("SELECT type, status FROM cta WHERE account_id=? ORDER BY id DESC", (a["id"],)).fetchone()
            accounts.append({
                **dict(a), "renews_in": (date.fromisoformat(a["renewal_date"]) - date.today()).days,
                "score": h.get("CurrentScore"), "previous_score": h.get("Score30dAgo"),
                "stale": bool(score) and pipeline.age_hours(score["as_of"]) > pipeline.STALE_AFTER_HOURS,
                "open_cases": sum(c["Status"] == "Open" for c in cases),
                "cta": dict(cta) if cta else None,
            })
        return {
            "accounts": accounts,
            "sources": [dict(r) for r in db.execute("SELECT * FROM sync_log")],
            "quarantine": [dict(r) for r in db.execute("SELECT * FROM quarantine")],
            "ctas": [cta_dict(db, r) for r in db.execute("SELECT * FROM cta ORDER BY id DESC")],
        }


@app.post("/api/sync")
def sync():
    """Re-reads every source. Records are upserted, so counts do not grow."""
    with lock:
        pipeline.load(state["db"], sources.extract())
        return overview()


@app.post("/api/reset")
def reset_demo():
    reset()
    return overview()


@app.post("/api/accounts/{account_id}/resync-gainsight")
def resync(account_id: str):
    with lock:
        now = datetime.now(UTC).isoformat(timespec="seconds")
        changed = state["db"].execute("UPDATE record SET as_of=? WHERE source='success' AND account_id=?",
                                      (now, account_id)).rowcount
        if not changed:
            raise HTTPException(404, "No Gainsight scorecard for this account")
        state["db"].commit()
        return overview()


@app.post("/api/accounts/{account_id}/run")
def run(account_id: str):
    with lock:
        db = state["db"]
        if not db.execute("SELECT 1 FROM account WHERE id=?", (account_id,)).fetchone():
            raise HTTPException(404, "No such account")
        result = agent.investigate(db, account_id)
        cta = result.get("cta")
        if cta:
            db.execute(
                "INSERT OR IGNORE INTO cta(key,account_id,type,priority,playbook,owner,due_date,summary,summary_by,"
                "evidence,status) VALUES(?,?,?,?,?,?,?,?,?,?,'proposed')",
                (cta["key"], account_id, cta["type"], cta["priority"], cta["playbook"], cta["owner"], cta["due_date"],
                 cta["summary"], cta["summary_by"], json.dumps(cta["evidence"])))
            db.commit()
            result["cta"] = cta_dict(db, db.execute("SELECT * FROM cta WHERE key=?", (cta["key"],)).fetchone())
        return result


@app.post("/api/ctas/{cta_id}/approve")
def approve(cta_id: int, body: Approve):
    """Delivers to each target once. A retry after a partial failure sends only what is missing."""
    with lock:
        db = state["db"]
        cta = cta_dict(db, find_cta(db, cta_id))
        if cta["status"] == "dismissed":
            raise HTTPException(409, "This Call to Action was dismissed")
        note = ""
        for target, payload in cta["payloads"].items():
            if target in cta["delivered"]:
                continue
            if target == "salesforce" and body.simulate_salesforce_outage:
                note = "Salesforce returned 503. Gainsight has the CTA; retry sends only the Salesforce task."
                continue
            prefix = "GS-CTA" if target == "gainsight" else "SF-TASK"
            db.execute("INSERT INTO delivery VALUES(?,?,?,?)",
                       (cta["key"], target, f"{prefix}-{cta['key'][:6]}", json.dumps(payload)))
        db.execute("UPDATE cta SET status=?, note=? WHERE id=?",
                   ("partly sent" if note else "sent", note, cta_id))
        db.commit()
        return cta_dict(db, find_cta(db, cta_id))


@app.post("/api/ctas/{cta_id}/dismiss")
def dismiss(cta_id: int, body: Dismiss):
    with lock:
        db = state["db"]
        if find_cta(db, cta_id)["status"] != "proposed":
            raise HTTPException(409, "Only a proposed Call to Action can be dismissed")
        db.execute("UPDATE cta SET status='dismissed', note=? WHERE id=?", (body.reason, cta_id))
        db.commit()
        return cta_dict(db, find_cta(db, cta_id))
