from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from noisecut import __version__, evaluate, gateway
from noisecut.answer import answer
from noisecut.corpus import BY_ID, PAGES
from noisecut.engine import Engine, search

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="search-noise-cutter", version=__version__)
eng = Engine()

GUIDED = [
    {"label": "can I fly with a lithium power bank",
     "note": "Three SEO pages outrank the real answer in plain search."},
    {"label": "why does my sourdough starter smell like nail polish",
     "note": "Syndicated copies and a 2020 'throw it out' page."},
    {"label": "how do I restart a heat pump after a power outage",
     "note": "Stale advice to bypass the compressor timer is dropped."},
    {"label": "how do I renew a passport",
     "note": "Not in the index: the agent says so instead of guessing."},
]


class SearchBody(BaseModel):
    query: str = Field(min_length=3, max_length=200)
    provider: str = Field(default="offline", pattern="^(offline|gateway)$")


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    return fwd or (request.client.host if request.client else "")


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "pages": len(PAGES),
            "gateway": gateway.gateway_url()}


@app.get("/guided")
def guided() -> list[dict]:
    return GUIDED


@app.post("/search")
def do_search(body: SearchBody, request: Request) -> dict:
    visitor = _visitor(request)
    res = search(eng, body.query.strip(), body.provider, visitor)
    res["baseline"] = [{"id": p.id, "site": p.site, "title": p.title, "date": p.date}
                       for p in eng.baseline(body.query)]
    res["answer"] = answer(body.query, res["results"], body.provider, visitor)
    return res


@app.get("/pages")
def pages() -> list[dict]:
    return [{"id": p.id, "site": p.site, "title": p.title, "date": p.date, "topic": p.topic}
            for p in PAGES]


@app.get("/pages/{pid}")
def page(pid: str) -> dict:
    p = BY_ID.get(pid)
    if not p:
        raise HTTPException(404, "no such page")
    return {"id": p.id, "site": p.site, "title": p.title, "date": p.date, "body": p.body}


@app.get("/eval")
def run_eval() -> dict:
    return evaluate.run(eng)


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
