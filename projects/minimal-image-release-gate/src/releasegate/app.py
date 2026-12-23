from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import attest
from .build import MAX_DEFINITION, DefinitionError
from .pipeline import Portfolio, Refused

app = FastAPI(title="Minimal image release gate")
portfolio = Portfolio()
PAGE = Path(__file__).with_name("static") / "index.html"


class BuildRequest(BaseModel):
    definition: str | None = None


class RetireRequest(BaseModel):
    digest: str


def known(name: str) -> str:
    if name not in portfolio.images:
        raise HTTPException(404, "no such image")
    return name


def summary(name: str) -> dict:
    record = portfolio.images[name]
    stable = record["stable"]
    shown = stable or record["last"]
    return {
        "name": name, "state": portfolio.state(name),
        "stable": stable["image"]["digest"] if stable else None,
        "candidate": record["candidate"]["image"]["digest"] if record["candidate"] else None,
        "size_mb": shown["image"]["size_mb"], "platforms": list(shown["image"]["platforms"]),
        "fixable": [f["id"] for f in portfolio.stable_findings(name) if f["blocks"]],
    }


def detail(name: str) -> dict:
    with portfolio.lock:
        record = portfolio.images[name]
        last, stable = record["last"], record["stable"]
        before = stable["image"]["packages"] if stable else {}
        changes = [{"package": p, "stable": before.get(p), "latest": v}
                   for p, v in sorted(last["image"]["packages"].items()) if stable and before.get(p) != v]
        changes += [{"package": p, "stable": v, "latest": None}
                    for p, v in sorted(before.items()) if p not in last["image"]["packages"]]
        return {
            **summary(name), "definition": record["definition"], "stages": last["stages"],
            "checks": last["report"]["checks"], "findings": last["report"]["findings"],
            "log": last["report"]["log"], "latest": last["image"]["digest"], "latest_size_mb": last["image"]["size_mb"],
            "changes": changes,
            "superseded": [{"digest": e["release"]["image"]["digest"], "retired": e["retired"]}
                           for e in record["retired"]],
        }


@app.get("/")
def page():
    return FileResponse(PAGE)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/portfolio")
def get_portfolio():
    with portfolio.lock:
        return {"images": [summary(n) for n in portfolio.images]}


@app.get("/api/images/{name}")
def get_image(name: str):
    return detail(known(name))


@app.post("/api/images/{name}/build")
def post_build(name: str, request: BuildRequest):
    known(name)
    if request.definition and len(request.definition) > MAX_DEFINITION:
        raise HTTPException(422, "definition is too long")
    try:
        portfolio.run(name, request.definition)
    except DefinitionError as exc:
        raise HTTPException(422, str(exc)) from exc
    return detail(name)


@app.post("/api/images/{name}/promote")
def post_promote(name: str):
    try:
        portfolio.promote(known(name))
    except Refused as exc:
        raise HTTPException(409, str(exc)) from exc
    return detail(name)


@app.post("/api/images/{name}/retire")
def post_retire(name: str, request: RetireRequest):
    try:
        portfolio.retire(known(name), request.digest)
    except Refused as exc:
        raise HTTPException(409, str(exc)) from exc
    return detail(name)


@app.post("/api/rebuild-affected")
def post_rebuild():
    return {"rebuilt": portfolio.rebuild_affected()}


@app.post("/api/reset")
def post_reset():
    portfolio.reset()
    return get_portfolio()


@app.get("/api/images/{name}/{document}")
def get_document(name: str, document: str):
    with portfolio.lock:
        last = portfolio.images[known(name)]["last"]
        if document == "sbom":
            return attest.sbom(name, last["image"])
        if document == "index":
            return last["image"]["index"]
        if document == "provenance" and last["provenance"]:
            return {"statement": last["provenance"], "signature": last["signature"].hex()}
    raise HTTPException(404, "no such document")
