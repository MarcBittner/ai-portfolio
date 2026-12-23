import threading
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import book, drafts, plays, triage

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="Pooled account triage desk")
app.mount("/static", StaticFiles(directory=STATIC), name="static")

lock = threading.Lock()


def fresh() -> dict:
    return {"accounts": {a["id"]: a for a in book.build()}, "done": {}, "taken": set(), "plays": {}}


state = fresh()


class Decision(BaseModel):
    action: str


def row(account_id: str) -> dict:
    account = state["accounts"].get(account_id)
    if not account:
        raise HTTPException(404, "no such account")
    result = triage.triage(account)
    if account_id in state["taken"] and result["lane"] != "person":
        motion = result["motion"] or "risk"
        result.update(lane="person", motion=motion, hours=triage.HOURS.get(motion, 2.0),
                      why="A person chose to take this account.")
    return {
        "id": account_id, "name": account["name"], "arr": account["arr"], "renewal_days": account["renewal_days"],
        "activation": round(triage.activation(account), 2), "status": state["done"].get(account_id), **result,
    }


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/book")
def get_book(hours: float = Query(20, ge=0, le=80)):
    with lock:
        rows = [row(i) for i in state["accounts"]]
        counts = {lane: sum(r["lane"] == lane for r in rows) for lane in triage.LANES}
        return {
            "rows": sorted(rows, key=lambda r: (-r["priority"], r["id"])), "lanes": triage.LANES, "counts": counts,
            "plan": triage.plan_week(rows, hours), "arr": sum(r["arr"] for r in rows),
        }


@app.get("/api/accounts/{account_id}")
def get_account(account_id: str):
    with lock:
        summary = row(account_id)
        account = dict(state["accounts"][account_id])
        queued = [t for t, ids in state["plays"].items() if account_id in ids]
    written = drafts.draft(account, summary) if summary["motion"] else None
    return {**summary, "account": account, "draft": written, "plays": queued}


@app.post("/api/accounts/{account_id}/decision")
def decide(account_id: str, decision: Decision):
    with lock:
        current = row(account_id)
        if decision.action == "take":
            state["taken"].add(account_id)
        elif decision.action in ("approve", "skip"):
            if not current["motion"]:
                raise HTTPException(409, "nothing to decide on this account")
            state["done"][account_id] = "approved" if decision.action == "approve" else "skipped"
        else:
            raise HTTPException(422, "action must be approve, skip or take")
        return row(account_id)


@app.get("/api/themes")
def get_themes():
    with lock:
        return [{**t, "queued": state["plays"].get(t["key"])} for t in plays.themes(list(state["accounts"].values()))]


@app.post("/api/themes/{key}/queue")
def queue_play(key: str):
    with lock:
        theme = next((t for t in plays.themes(list(state["accounts"].values())) if t["key"] == key), None)
        if not theme:
            raise HTTPException(404, "no such theme")
        invited = [i for i in theme["accounts"] if row(i)["lane"] != "person"]
        state["plays"][key] = invited
        return {"invited": len(invited), "held_for_person": len(theme["accounts"]) - len(invited)}


@app.post("/api/reset")
def reset():
    with lock:
        state.clear()
        state.update(fresh())
    return {"status": "reset"}
