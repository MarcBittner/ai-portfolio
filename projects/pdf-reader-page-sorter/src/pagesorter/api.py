import json
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles

from pagesorter import requests, run

ROOT = Path(__file__).parent.parent.parent
WEB = ROOT / "web"
MODE = Query("pages", pattern="^(every|documents|pages|free)$")

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/run")
def sort_pages(mode: str = MODE):
    result, alone = run.run(mode), run.run("free")
    papers = run.load("pages")
    for page, free in zip(result["pages"], alone["pages"], strict=True):
        page["plain"] = papers[page["doc"]][page["page"] - 1]["text"]
        page["plain_facts"] = free["facts"]
    result["free_only"] = {k: alone[k] for k in ("missing", "wrong", "person", "facts", "missed_ai")}
    return result


@app.get("/api/requests")
def download(mode: str = MODE):
    if mode == "free":
        raise HTTPException(422, "The free reader alone is a comparison, not a way to load.")
    return Response(
        json.dumps(requests.build(mode), indent=2),
        media_type="application/json",
        headers={"Content-Disposition": f'attachment; filename="data-sources-{mode}.json"'},
    )


@app.get("/decision")
def decision():
    return PlainTextResponse((ROOT / "docs" / "adr-0001.md").read_text(), media_type="text/plain; charset=utf-8")


@app.get("/")
def index():
    return FileResponse(WEB / "index.html")


app.mount("/tiles", StaticFiles(directory=WEB / "tiles"), name="tiles")
