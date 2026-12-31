from pathlib import Path
from typing import Literal

from fastapi import FastAPI
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from blueprint import domain

app = FastAPI(title="Service agent blueprint")
STATIC = Path(__file__).parent / "static"
Reason = Literal[tuple(domain.REASONS)]
Answer = Literal[tuple(domain.ANSWERS)]
Guard = Literal[tuple(domain.GUARDS)]


class Design(BaseModel):
    changes: dict[Reason, dict[Answer, bool]] = {}
    off: list[Guard] = []
    contained: int = Field(65, ge=0, le=100)
    saved: int = Field(35, ge=0, le=100)
    rate: float = Field(0.9, ge=0, le=20)
    build: int = Field(120000, ge=0, le=10_000_000)

    def args(self):
        return dict(changes=self.changes, off=set(self.off), contained=self.contained, saved=self.saved, rate=self.rate, build=self.build)


class Message(Design):
    text: str = Field(min_length=1, max_length=300)
    verified: bool = False


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/start")
def start():
    return {"client": domain.CLIENT, "answers": domain.ANSWERS, "guards": domain.GUARDS}


@app.post("/api/design")
def design(d: Design):
    return domain.design(**d.args())


@app.post("/api/try")
def attempt(m: Message):
    return domain.route(m.text, m.verified, domain.reasons(m.changes), set(m.off))


@app.post("/api/sheet", response_class=PlainTextResponse)
def sheet(d: Design):
    return domain.sheet(**d.args())


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")
