from pathlib import Path

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from aitriage import __version__, cases, containment, note
from aitriage.events import day
from aitriage.rules import RULES, self_test

HERE = Path(__file__).parent
app = FastAPI(title="cloud-ai-activity-triage", version=__version__)


class NoteIn(BaseModel):
    case_id: str
    simulate_bad: bool = False


class ActIn(BaseModel):
    case_id: str
    action_id: str
    step: str


def _case(case_id: str) -> dict:
    c = next((c for c in cases.build() if c["id"] == case_id), None)
    if c is None:
        raise HTTPException(404, "no such case")
    return c


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__}


@app.get("/api/cases")
def list_cases(x_session: str = Header("anon")) -> dict:
    s = containment.session(x_session[:40])
    return {"cases": cases.build(), "events_scanned": len(day()), "state": s.state, "audit": s.audit[-30:]}


@app.get("/api/rules")
def rules() -> list[dict]:
    return [{k: r[k] for k in ("id", "name", "technique", "tactic", "weight", "logic", "contain")} | {"tests": self_test(r)} for r in RULES]


@app.get("/api/identities")
def identities() -> list[dict]:
    return cases.inventory()


@app.get("/api/eval")
def eval_() -> dict:
    return cases.evaluation()


@app.post("/api/note")
def draft(body: NoteIn, request: Request) -> dict:
    visitor = request.headers.get("x-forwarded-for", request.client.host if request.client else "").split(",")[0].strip()
    return note.draft(_case(body.case_id), visitor, body.simulate_bad)


@app.post("/api/act")
def act(body: ActIn, x_session: str = Header("anon")) -> dict:
    s = containment.session(x_session[:40])
    ok, msg = s.act(body.case_id, body.action_id, body.step)
    return {"ok": ok, "message": msg, "state": s.state, "audit": s.audit[-30:]}


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(HERE / "static" / "index.html")
