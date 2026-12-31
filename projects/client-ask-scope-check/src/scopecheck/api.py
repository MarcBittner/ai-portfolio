from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import contract as c
from . import core

STATIC = Path(__file__).with_name("static")
app = FastAPI(title="Client request checked against the contract", docs_url=None, redoc_url=None)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/start")
def start():
    pages = [[{"n": n, "title": t, "sentences": s} for n, t, s in page] for page in c.PAGES]
    return {"title": c.TITLE, "parties": c.PARTIES, "pages": pages, "mails": c.MAILS, "removable": core.removable(),
            "rate": c.RATE, "per_day": c.EXTRA_HOURS_PER_DAY, "max_hours": core.MAX_HOURS, "recorded": core.recorded(),
            "hours_table": [{"n": n, "name": name, "hours": h} for n, h, _, name in c.DELIVERABLES]}


@app.get("/api/check")
def check(mail: str = Query(max_length=20), hours: int | None = Query(None, ge=1, le=core.MAX_HOURS),
          take: str | None = Query(None, max_length=60)):
    try:
        return core.check(mail, hours, None if take is None else take.split(","))
    except KeyError:
        raise HTTPException(404, "There is no such mail.") from None


@app.get("/")
def page():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
