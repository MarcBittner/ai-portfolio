import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.staticfiles import StaticFiles

from .data import SPECIALTIES, STATES, TODAY
from .gate import DRAFTS, blocked_on, review
from .search import LEGACY_CFM, connect, run_legacy, run_new

app = FastAPI(title="Physician search cutover gate")
db = connect()


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/meta")
def meta():
    drafts = [{"id": d, "title": t, "status": review(db, d)["status"]} for d, t in DRAFTS.items()]
    return {"drafts": drafts, "specialties": SPECIALTIES, "states": STATES, "today": TODAY,
            "legacy": LEGACY_CFM.read_text()}


@app.get("/api/review/{draft}")
def get_review(draft: str, signed_off: bool = False):
    if draft not in DRAFTS:
        raise HTTPException(404, "unknown draft")
    return review(db, draft, signed_off)


@app.get("/api/search")
def search(
    specialty: str | None = None,
    state: str | None = None,
    available_by: int | None = Query(None, ge=2000, le=2100),
    sponsor_visa: bool = False,
):
    wanted = {"specialty": specialty, "state": state, "available_by": available_by, "sponsor_visa": sponsor_visa}
    new = run_new(db, "draft4", wanted)
    old = run_legacy(db, wanted)
    kept = {r["id"] for r in new}
    withheld = []
    for r in old:
        if r["id"] not in kept:
            record = db.execute("SELECT * FROM physician WHERE id = ?", (r["id"],)).fetchone()
            withheld.append(dict(r, reason=blocked_on(record)))
    return {"rows": new, "old_count": len(old), "withheld": withheld}


web = Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web" / "dist"))
if web.is_dir():
    app.mount("/", StaticFiles(directory=web, html=True), name="web")
