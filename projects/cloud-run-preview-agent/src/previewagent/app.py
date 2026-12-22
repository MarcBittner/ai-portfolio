from importlib.resources import files
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from . import agent, catalog, comment

app = FastAPI(title="Cloud Run preview agent")


class Ask(BaseModel):
    number: Literal[101, 102, 103]
    public_access: bool
    data_mode: Literal["synthetic", "production_copy"]
    ttl_hours: Literal[0, 72]
    max_instances: Literal[2, 20]
    fixed: bool = False

    def result(self) -> dict:
        settings = {key: getattr(self, key) for key in catalog.CHOICES}
        return agent.run(self.number, settings, self.fixed)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/", response_class=HTMLResponse)
def index():
    return files("previewagent").joinpath("index.html").read_text()


@app.get("/api/pulls")
def pulls():
    return [{"number": n, **{k: pr[k] for k in ("title", "author", "files", "asks")}}
            for n, pr in catalog.PULL_REQUESTS.items()]


@app.post("/api/run")
def run(ask: Ask):
    return ask.result()


@app.post("/api/promote")
def promote(ask: Ask):
    try:
        return agent.rollout(ask.result())
    except ValueError as error:
        raise HTTPException(409, str(error)) from error


@app.post("/api/comment")
def write_comment(ask: Ask, request: Request):
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    return comment.write(ask.result(), visitor)
