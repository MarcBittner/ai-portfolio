import base64
import hashlib
import os
from pathlib import Path
from typing import Annotated
from xml.sax.saxutils import quoteattr

from fastapi import FastAPI, Request, Response
from fastapi import Path as Param
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, StrictInt, field_validator

from . import sample
from .store import NothingToMove, Plan, Refused, Stale, Store

MAX_BODY = 2_000_000
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web" / "dist"))
Workspace = Annotated[str, Param(pattern=r"^[A-Za-z0-9-]{8,40}$")]
Cell = tuple[
    Annotated[StrictInt, Field(ge=0, lt=len(sample.load().lines))],
    Annotated[StrictInt, Field(ge=0, lt=12)],
    Annotated[StrictInt, Field(ge=0, le=10**12)],
]

app = FastAPI(title="Spend Plan Spread Grid")
store = Store()


class Publish(BaseModel):
    epoch: str = Field(max_length=20)
    revision: StrictInt
    analyst: str = Field(min_length=1, max_length=40)
    note: str = Field(max_length=2000)
    draft: str = Field(min_length=8, max_length=40)
    cells: list[Cell] = Field(min_length=1)

    @field_validator("cells")
    @classmethod
    def one_amount_per_cell(cls, cells: list[Cell]) -> list[Cell]:
        if len({(line, month) for line, month, _ in cells}) != len(cells):
            raise ValueError("a cell appears twice")
        return cells


@app.middleware("http")
async def limit_body(request: Request, call_next):
    length = request.headers.get("content-length", "0")
    if request.method == "POST" and "transfer-encoding" in request.headers:
        return JSONResponse({"detail": "Send a content length."}, 411)
    if not length.isdigit() or int(length) > MAX_BODY:
        return JSONResponse({"detail": "The request is too large."}, 413)
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["cache-control"] = "no-store"
    return response


def summary(plan: Plan) -> dict:
    return {"epoch": plan.epoch, "revision": plan.revision, "history": plan.history}


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/plans/{workspace}")
def read_plan(workspace: Workspace):
    data = sample.load()
    with store.lock:
        plan = store.get(workspace)
        return summary(plan) | {
            "fiscalYear": 2027,
            "closed": sample.CLOSED,
            "lines": data.lines,
            "allotments": data.allotments,
            "values": [plan.values[i : i + 12] for i in range(0, len(plan.values), 12)],
        }


@app.get("/api/plans/{workspace}/commitments.xml")
def read_commitments(workspace: Workspace):
    data = sample.load()
    with store.lock:
        plan = store.get(workspace)
        epoch, revision, committed = plan.epoch, plan.revision, list(plan.committed)
    out = [f'<commitments epoch="{epoch}" revision="{revision}">']
    for i, (office, program, kind) in enumerate(data.lines):
        out.append(
            f'<line id="{i}" office={quoteattr(office)} program={quoteattr(program)} objectClass={quoteattr(kind)}>'
        )
        for month in range(12):
            obligated, commit = data.obligated[i * 12 + month], committed[i * 12 + month]
            if obligated or commit:
                out.append(f'<month n="{month}" obligated="{obligated}" committed="{commit}"/>')
        out.append("</line>")
    out.append("</commitments>")
    return Response("".join(out), media_type="application/xml")


@app.post("/api/plans/{workspace}/publish")
def publish(workspace: Workspace, body: Publish):
    try:
        plan = store.publish(workspace, body.epoch, body.revision, body.analyst, body.note, body.draft, body.cells)
    except Stale as stale:
        return JSONResponse(summary(stale.plan) | {"same_run": stale.same_run}, 409)
    except Refused as refused:
        return JSONResponse({"breaks": refused.breaks}, 422)
    return summary(plan)


@app.post("/api/plans/{workspace}/second-analyst")
def second_analyst(workspace: Workspace):
    try:
        return summary(store.second_analyst(workspace))
    except NothingToMove:
        return JSONResponse({"detail": "The contract has already moved. Reset the sample data to see it again."}, 409)


@app.post("/api/plans/{workspace}/reset")
def reset(workspace: Workspace):
    return summary(store.reset(workspace))


def widget_file(name: str) -> bytes | None:
    path = WEB / "widget" / name
    return path.read_bytes() if path.is_file() else None


@app.get("/widget/{name}")
def widget(name: str, request: Request):
    """The grid as an analytics custom widget. The manifest needs an absolute address and a hash of the script."""
    script = widget_file("spend-plan-grid.js")
    manifest = widget_file("spend-plan-grid.json")
    if name not in ("spend-plan-grid.js", "spend-plan-grid.json") or script is None or manifest is None:
        return JSONResponse({"detail": "Not found"}, 404)
    headers = {"access-control-allow-origin": "*"}
    if name.endswith(".js"):
        return Response(script, media_type="text/javascript", headers=headers)
    scheme = request.headers.get("x-forwarded-proto", request.url.scheme)
    address = f"{scheme}://{request.url.netloc}/widget/spend-plan-grid.js"
    digest = "sha256-" + base64.b64encode(hashlib.sha256(script).digest()).decode()
    text = manifest.decode().replace("__URL__", address).replace("__INTEGRITY__", digest)
    return Response(text, media_type="application/json", headers=headers)


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
