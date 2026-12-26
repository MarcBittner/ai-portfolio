"""Serves the built page. All planning runs in the browser, so nothing a visitor types reaches this server."""
import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

app = FastAPI(title="Alert promise quarter planner", docs_url=None, redoc_url=None, openapi_url=None)


@app.get("/health")
async def health():
    return {"ok": True}


@app.exception_handler(404)
async def lost(request, error):
    return HTMLResponse('<!doctype html><meta name="viewport" content="width=device-width"><title>No page here</title>'
                        '<p>There is no page at this address.</p><p><a href="/">Open the alert promise quarter planner</a></p>', status_code=404)


dist = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
if dist.is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True))
