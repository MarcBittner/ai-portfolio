from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel

from pkgdesk import __version__, state

HERE = Path(__file__).parent
app = FastAPI(title="parametric-package-deployment-desk", version=__version__)


class Standards(BaseModel):
    yaml: str


class Fix(BaseModel):
    guid: str
    tag: str | None = None
    length_ft: float | None = None


class Split(BaseModel):
    guid: str


class Note(BaseModel):
    project: str
    kind: str = "requirement"
    text: str


def proj(pid: str):
    p = state.DESK.projects.get(pid)
    if p is None:
        raise HTTPException(404, "unknown project")
    return p


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "projects": len(state.DESK.projects)}


@app.get("/api/projects")
def projects() -> dict:
    out = []
    for p in state.DESK.projects.values():
        v = p.view()
        cur = next((s["label"] for s in v["stages"] if s["state"] == "current"), "Delivered")
        out.append({"id": p.pid, "title": p.meta["title"], "customer": p.meta["customer"], "site": p.meta["site"],
                    "feeders": len(v["rows"]), "stage": cur, "stages": v["stages"]})
    return {"projects": out}


@app.get("/api/projects/{pid}")
def project(pid: str) -> dict:
    return proj(pid).view()


@app.post("/api/projects/{pid}/standards")
def set_standards(pid: str, body: Standards) -> dict:
    try:
        proj(pid).set_standards(body.yaml)
    except ValueError as e:
        raise HTTPException(422, str(e)) from None
    return proj(pid).view()


@app.post("/api/projects/{pid}/confirm")
def confirm(pid: str) -> dict:
    proj(pid).confirm()
    return proj(pid).view()


@app.post("/api/projects/{pid}/renames")
def renames(pid: str) -> dict:
    proj(pid).apply_renames()
    return proj(pid).view()


@app.post("/api/projects/{pid}/fix")
def fix(pid: str, body: Fix) -> dict:
    try:
        proj(pid).fix(body.guid, body.tag, body.length_ft)
    except KeyError:
        raise HTTPException(404, "unknown feeder") from None
    except ValueError as e:
        raise HTTPException(422, str(e)) from None
    return proj(pid).view()


@app.post("/api/projects/{pid}/split")
def split(pid: str, body: Split) -> dict:
    try:
        proj(pid).split(body.guid)
    except KeyError:
        raise HTTPException(404, "unknown feeder") from None
    except ValueError as e:
        raise HTTPException(409, str(e)) from None
    return proj(pid).view()


@app.post("/api/projects/{pid}/deliver")
def deliver(pid: str) -> dict:
    try:
        return proj(pid).deliver()
    except PermissionError as e:
        raise HTTPException(409, str(e)) from None


@app.get("/api/projects/{pid}/schedule.csv", response_class=PlainTextResponse)
def schedule_csv(pid: str) -> str:
    p = proj(pid)
    return p.schedule_csv(p.rows())


@app.get("/api/notes")
def notes() -> dict:
    return {"notes": state.DESK.notes}


@app.post("/api/notes")
def add_note(body: Note) -> dict:
    if body.project not in state.DESK.projects:
        raise HTTPException(404, "unknown project")
    if body.kind not in ("requirement", "bug", "config") or not body.text.strip():
        raise HTTPException(422, "kind must be requirement, bug or config, and text is required")
    n = {"id": len(state.DESK.notes) + 1, "project": body.project, "kind": body.kind, "text": body.text.strip()[:400], "status": "backlog"}
    state.DESK.notes.append(n)
    return n


@app.post("/api/reset")
def reset() -> dict:
    state.reset()
    return {"reset": True}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(HERE / "static" / "index.html")
