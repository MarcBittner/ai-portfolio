"""The web side: one page, one run, one playbook. Nothing a visitor sends is kept."""

import html
import threading
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, HTMLResponse, PlainTextResponse

from . import service
from .model import AI_STEPS

STATIC = Path(__file__).parent / "static"


@asynccontextmanager
async def lifespan(_):
    # the comparison of the four steps takes seconds on a small server; do it before the first press needs it
    threading.Thread(target=service.compared, daemon=True).start()
    yield


app = FastAPI(title="Which step should AI take first", docs_url=None, redoc_url=None, openapi_url=None,
              lifespan=lifespan)


def _step(step: str) -> str:
    if step not in AI_STEPS:
        raise HTTPException(422, "Choose concept drawings, tech pack, selling pictures or line sheet.")
    return step


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def page():
    return FileResponse(STATIC / "index.html", media_type="text/html")


@app.get("/api/start")
def start():
    return {**service.start(), "assumptions": service.assumptions(), "forty": service.forty()}


@app.get("/api/run")
def run(step: str = Query(max_length=20)):
    return service.run(_step(step))


@app.get("/last-season.csv")
def record():
    return PlainTextResponse(service.csv_text(), media_type="text/csv",
                             headers={"content-disposition": 'attachment; filename="last-season.csv"'})


@app.get("/playbook")
def playbook(step: str = Query(max_length=20)):
    b = service.playbook(_step(step))
    e = html.escape
    sources = "".join(f'<li><a href="{e(url)}">{e(name)}</a></li>' for name, url in b["sources"])
    page = (STATIC / "playbook.html").read_text()
    values = {
        "name": e(b["name"]),
        "decision": "".join(f"<p>{e(x)}</p>" for x in b["decision"]),
        "before": e(b["before"]), "after": e(b["after"]), "into": e(b["into"]), "out": e(b["out"]),
        "refuses": e(b["refuses"]), "weeks": "".join(f"<li>{e(x)}</li>" for x in b["weeks"]),
        "watch": e(b["watch"]), "stop": e(b["stop"]), "rights": e(b["rights"]),
        "sources": f"<ul>{sources}</ul>" if sources else "",
    }
    for key, value in values.items():
        page = page.replace("{{" + key + "}}", value)
    return HTMLResponse(page)
