from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import catalog, measures, note, warehouse

STATIC = Path(__file__).parent / "static"
DB = warehouse.build()

app = FastAPI(title="Report tie-out desk")
app.mount("/static", StaticFiles(directory=STATIC), name="static")


def _rules(rules: str) -> set[str]:
    chosen = {r for r in rules.split(",") if r}
    unknown = chosen - set(measures.RULES)
    if unknown:
        raise HTTPException(422, f"unknown rule: {', '.join(sorted(unknown))}")
    return chosen


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/rules")
def rules_list():
    return [{"key": k, "label": v[0], "on": k in measures.DEFAULT_RULES} for k, v in measures.RULES.items()]


@app.get("/api/tieout")
def tieout(rules: str = Query(",".join(measures.DEFAULT_RULES))):
    return measures.tie_out(DB, _rules(rules))


@app.post("/api/note")
def draft_note(request: Request, rules: str = Query(",".join(measures.DEFAULT_RULES))):
    visitor = request.client.host if request.client else ""
    return note.draft(measures.tie_out(DB, _rules(rules)), visitor)


@app.get("/api/dictionary")
def dictionary():
    return {"metrics": catalog.METRICS, "reports": catalog.duplicate_reports(DB),
            "collected_cents": catalog.collected_cents(DB)}


@app.get("/api/access")
def access(user: str, filtered: bool = True):
    if user not in catalog.USERS:
        raise HTTPException(422, "unknown user")
    return catalog.access_test(DB, user, filtered)
