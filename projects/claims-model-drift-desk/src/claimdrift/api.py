import threading
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from .data import MONTHS
from .store import LIMITS, NULL_SQL, Desk, Refused

app = FastAPI(title="Claims model drift desk")
desk = Desk()
lock = threading.Lock()


class Act(BaseModel):
    action: str = Field(max_length=20)
    who: str = Field(default="", max_length=40)


class Approve(BaseModel):
    who: str = Field(default="", max_length=40)


def run(fn, *args):
    with lock:
        try:
            return fn(*args)
        except KeyError as exc:
            raise HTTPException(404, "unknown month") from exc
        except Refused as exc:
            raise HTTPException(409, str(exc)) from exc


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def page():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/api/overview")
def overview():
    def build():
        return {"baseline": desk.baseline, "limits": LIMITS, "sql": NULL_SQL, "months": [desk.review(x) for x in MONTHS], "log": desk.log}
    return run(build)


@app.post("/api/months/{month}/act")
def act(month: str, body: Act):
    return run(desk.act, month, body.action, body.who)


@app.post("/api/months/{month}/approve")
def approve(month: str, body: Approve):
    return run(desk.approve, month, body.who)


@app.get("/api/months/{month}/evidence", response_class=PlainTextResponse)
def evidence(month: str):
    return PlainTextResponse(run(desk.evidence_pack, month), headers={"Content-Disposition": f'attachment; filename="evidence-{month}.md"'})


@app.post("/api/reset")
def reset():
    run(desk.reset)
    return {"status": "reset"}
