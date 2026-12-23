from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from .store import Problem, Store

app = FastAPI(title="Indirect tax integration desk")
store = Store()
STATIC = Path(__file__).parent / "static"

Text = Field(max_length=80)


class Actor(BaseModel):
    name: str = Field("Tax analyst", max_length=80)


class CertificateIn(Actor):
    number: str = Text
    expires: str = Text


class Change(BaseModel):
    jurisdiction: str = Text
    product: str = Text
    tax_type: str = Field(pattern="^(sales tax|use tax|VAT|GST)$")
    rate: str = Field(max_length=10)
    effective: str = Text
    author: str = Text


@app.exception_handler(Problem)
def problem(_: Request, exc: Problem):
    return JSONResponse({"detail": str(exc)}, status_code=exc.status)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/state")
def state():
    return store.state()


@app.post("/api/reset")
def reset():
    store.reset()
    return store.state()


@app.post("/api/documents/{doc_id}/post")
def post_document(doc_id: str):
    return store.post(doc_id)


@app.post("/api/documents/{doc_id}/reissue")
def reissue(doc_id: str, actor: Actor):
    store.reissue(doc_id, actor.name)
    return store.state()


@app.post("/api/documents/{doc_id}/certificate")
def certificate(doc_id: str, body: CertificateIn):
    store.add_certificate(doc_id, body.number, body.expires, body.name)
    return store.state()


@app.post("/api/changes")
def propose(body: Change):
    return store.propose(**body.model_dump())


@app.post("/api/changes/{change_id}/approve")
def approve(change_id: int, actor: Actor):
    return store.approve(change_id, actor.name)
