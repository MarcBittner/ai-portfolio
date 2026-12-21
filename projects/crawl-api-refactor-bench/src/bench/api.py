import os
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

from . import parsers
from .bench import compare
from .pages import make_page
from .render import render, rendering_mode

app = FastAPI(title="Crawl API refactor bench")
STATIC = Path(__file__).parent / "static"
PARSERS = {"legacy": parsers.legacy, "refactored": parsers.fast}


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/info")
def info():
    return {"rendering": rendering_mode(), "deploy": os.environ.get("DEPLOY_TARGET", "container")}


@app.get("/api/page/{page_id}")
def page(page_id: int):
    if not 0 <= page_id < 10_000:
        raise HTTPException(404, "page id out of range")
    p = make_page(page_id)
    return {"id": p["id"], "kind": p["kind"], "bytes": len(p["html"]), "html_head": p["html"][:300]}


@app.get("/api/extract/{page_id}")
def extract(page_id: int, parser: str = "refactored"):
    if parser not in PARSERS:
        raise HTTPException(400, "parser must be legacy or refactored")
    if not 0 <= page_id < 10_000:
        raise HTTPException(404, "page id out of range")
    p = make_page(page_id)
    html = render(p["html"]) if p["kind"] == "script" else p["html"]
    items = PARSERS[parser](html)
    return {
        "id": page_id,
        "kind": p["kind"],
        "parser": parser,
        "rendering": rendering_mode(),
        "count": len(items),
        "items": items[:5],
    }


@app.get("/api/bench")
def bench(pages: int = 40):
    return compare(max(10, min(pages, 400)))
