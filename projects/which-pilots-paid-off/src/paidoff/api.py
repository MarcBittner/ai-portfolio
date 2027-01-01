"""The web app. It keeps nothing about a visitor: the three chosen ideas travel in the address."""

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, Response
from fastapi.staticfiles import StaticFiles

from paidoff import pages, view
from paidoff.run import DATA, run

WEB = Path(__file__).parent / "web"


@asynccontextmanager
async def lifespan(_: FastAPI):
    run()
    yield


app = FastAPI(title="Which pilots paid off", lifespan=lifespan)


def _ids(text: str | None, most: int = 3) -> list[str]:
    ids = [k for k in (text or "").split(",") if k]
    if len(ids) > most or len(set(ids)) != len(ids) or any(k not in run() for k in ids):
        raise HTTPException(422, "Name at most three different ideas from the list.")
    return ids


def _three(text: str | None) -> list[str]:
    ids = view.start() if text is None else _ids(text)
    if len(ids) != 3:
        raise HTTPException(422, "Tick three ideas first.")
    return ids


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/view")
def api_view(three: str | None = None, was: str = ""):
    return view.view(view.start() if three is None else _ids(three), _ids(was))


@app.get("/board", response_class=HTMLResponse)
def board(three: str | None = None):
    return pages.board(_three(three))


@app.get("/sum/total", response_class=HTMLResponse)
def total(three: str | None = None):
    return pages.total_page(_three(three))


@app.get("/sum/{idea}", response_class=HTMLResponse)
def sum_page(idea: str, three: str | None = None):
    if idea not in run():
        raise HTTPException(404, "No such idea.")
    return pages.sum_page(idea, _three(three))


@app.get("/data/{idea}/{kind}.csv")
def download(idea: str, kind: str):
    if idea not in run() or kind not in ("weeks", "log"):
        raise HTTPException(404, "No such file.")
    with open(DATA / f"{kind}.csv") as f:
        header = next(f)
        body = header + "".join(line for line in f if line.startswith(idea + ","))
    return Response(body, media_type="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="{idea}-{kind}.csv"'})


app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
