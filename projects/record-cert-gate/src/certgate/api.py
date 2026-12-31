from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from certgate import release

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="Record software release gate", docs_url=None, redoc_url=None, openapi_url=None)


class Ask(BaseModel):
    removed: list[str] = Field(default_factory=list, max_length=20)
    attached: list[str] | None = Field(default=None, max_length=20)


@app.middleware("http")
async def no_store(request, call_next):
    response = await call_next(request)
    response.headers["Cache-Control"] = "private, no-store"
    return response


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/release")
def first():
    shown = ("cite", "title", "link", "quotes", "method", "also")
    rules = {k: {f: v.get(f) for f in shown} for k, v in release.RULES.items()}
    return {"rules": rules, "readOn": release.READ_ON, "textAsOf": release.TEXT_AS_OF, "attached": release.FIRST,
            "changes": release.check()["changes"]}


@app.post("/api/check")
def check(ask: Ask):
    return release.check(ask.removed, ask.attached)


@app.get("/")
def page():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
