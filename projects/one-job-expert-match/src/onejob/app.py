"""The web server. It takes the amendment from the request and keeps nothing."""
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.staticfiles import StaticFiles

from . import engine, evaluate, invite
from .corpus import corpus

WEB = Path(__file__).resolve().parents[2] / "web" / "dist"
app = FastAPI(title="One-job expert match", docs_url=None, redoc_url=None, openapi_url=None)
@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/start")
def start():
    head = corpus().header("s1")
    return {"today": "Monday, January 4, 2027", "due": "Thursday, January 28, 2027", "solicitation": head,
            "people": len(corpus().people), "jobs": len(corpus().jobs)}


@app.get("/api/run")
def run(amendment: str = Query("0", pattern="^[012]$")):
    return engine.run("s1", int(amendment))


@app.get("/api/solicitation")
def solicitation(amendment: str = Query("0", pattern="^[012]$")):
    c = corpus()
    return {"text": c.text("s1", int(amendment)), "change": c.change("s1", int(amendment))}


@app.get("/api/invite")
def invitation(requirement: int = Query(ge=1, le=5), person: str = Query(max_length=8),
               amendment: str = Query("0", pattern="^[012]$")):
    text = invite.draft("s1", int(amendment), requirement, person)
    if text is None:
        raise HTTPException(409, "This person is not listed for that requirement under this text.")
    return {"text": text}


@app.get("/api/count")
def count():
    return evaluate.count()


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
