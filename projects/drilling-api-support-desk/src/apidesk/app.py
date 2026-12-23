from pathlib import Path

from fastapi import FastAPI, Header, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import diagnose, mockapi, tickets

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="Drilling API support desk")


class Ask(BaseModel):
    url: str = Field(min_length=1, max_length=600)
    auth: str = Field(default="", max_length=200)
    goal: str = Field(default="rows", pattern="^(rows|latest|all)$")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/v1/data/{dataset}")
def data(dataset: str, request: Request, authorization: str = Header(default="")):
    status, body = mockapi.call(f"/api/v1/data/{dataset}?{request.url.query}", authorization)
    return JSONResponse(body, status_code=status)


@app.get("/api/desk")
def desk():
    return {"tickets": tickets.TICKETS, "dictionary": mockapi.DICTIONARY}


@app.post("/api/desk/run")
def run(ask: Ask):
    status, body = mockapi.call(ask.url, ask.auth)
    if "records" in body:
        body = {**body, "records": body["records"][:3]}
    return {"status": status, "body": body}


@app.post("/api/desk/fix")
def fix(ask: Ask):
    return diagnose.fix(ask.url, ask.auth, ask.goal)


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
