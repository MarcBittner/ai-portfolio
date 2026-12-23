from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, PlainTextResponse

from . import model

app = FastAPI(title="BWR change impact review")
PAGE = Path(__file__).parent / "web" / "index.html"


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/packages")
def packages():
    return {
        "baseline": model.BASELINE,
        "packages": [{"id": key, **value} for key, value in model.PACKAGES.items()],
    }


@app.post("/api/review")
def review(design: model.Design):
    return model.review(design)


@app.post("/api/record", response_class=PlainTextResponse)
def record(design: model.Design):
    title = next((f"{k} {v['title']}" for k, v in model.PACKAGES.items() if v["design"] == design), "edited design")
    return model.record(design, title)


@app.get("/")
def page():
    return FileResponse(PAGE)
