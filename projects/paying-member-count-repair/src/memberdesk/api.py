"""Everything is counted once at start from the made-up month. A visitor's choice lives in the
visitor's own page, so two visitors never see each other's."""

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

from memberdesk import desk, experiment, generate

STATIC = Path(__file__).parent / "static"
STATE: dict = {}


def prepare() -> dict:
    month = desk.Month(generate.month())
    views = {}
    for repair in desk.REPAIRS:
        view = month.view(repair)
        for step in view["walk"]["steps"]:
            del step["by_user"]
        views[repair] = view
    leaks = []
    for n, leak in enumerate(generate.PLANTED_LEAKS):
        insert_id = month.events[f"leak{n}"][0]["insert_id"]
        leaks.append({"sent": leak["page_path"], "name": leak["document_name"], "analyst_sees": month.page_types[insert_id]})
    return {"views": views, "leaks": {"planted": leaks, "got_through": month.leaks_through},
            "four_hundred": experiment.four_hundred(), "resends": month.resends}


@asynccontextmanager
async def lifespan(_app):
    STATE.update(prepare())
    yield


app = FastAPI(title="Paying member count repair", lifespan=lifespan)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/view")
def view(repair: str = "none"):
    if repair not in STATE["views"]:
        raise HTTPException(422, "Choose one of: none, chart, warehouse, source.")
    return {**STATE["views"][repair], "leaks": STATE["leaks"], "four_hundred": STATE["four_hundred"], "resends": STATE["resends"]}


@app.get("/")
def page():
    return FileResponse(STATIC / "index.html")
