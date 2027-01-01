"""The web app. It holds no state: the two switches live in the visitor's page."""

import os
from pathlib import Path

import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

from . import bench

STATIC = Path(__file__).resolve().parent / "static"
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
bench.load()  # a missing or broken data file stops the start, not the first visitor


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def page():
    return FileResponse(STATIC / "index.html")


@app.get("/app.js")
def script():
    return FileResponse(STATIC / "app.js", media_type="text/javascript")


@app.get("/style.css")
def style():
    return FileResponse(STATIC / "style.css", media_type="text/css")


@app.get("/api/sort")
def sort(rules: bool = False, larger: bool = False):
    if larger and not rules:
        raise HTTPException(422, "The larger model is only asked with rule text: code checks the quoted sentence.")
    way = "cascade" if larger else "found" if rules else "short"
    b = bench.load()
    pairs = {"short": [], "found": [("found", "short")], "cascade": [("cascade", "found"), ("cascade", "large")]}
    return {
        **b.run(way),
        "comparisons": [b.compare(*pair) for pair in pairs[way]],
        "expectations": b.expectations(),
        "silent": b.silent(),
        "prices": b.prices,
        "read_on": b.read_on,
    }


@app.get("/api/product/{number}")
def product(number: int):
    b = bench.load()
    if not 1 <= number <= len(b.products):
        raise HTTPException(404, "There is no product with that number.")
    return b.product(number)


def main():
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "8080")), log_level="warning")


if __name__ == "__main__":
    main()
