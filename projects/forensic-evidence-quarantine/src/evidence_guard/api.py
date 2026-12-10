from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import analyst, case, evaluate, intake
from .custody import Custody

app = FastAPI(title="forensic-evidence-quarantine")
STATIC = Path(__file__).parent / "static"


class State:
    def __init__(self) -> None:
        self.items = {a["id"]: intake.inspect(a) for a in case.ARTIFACTS}
        self.log = Custody()
        for i in self.items.values():
            why = ", ".join(h["rule"] for h in i["hits"]) or ", ".join(sorted(set(i["secrets"]))) or "no findings"
            self.log.add(i["status"], i["id"], f"sha256 {i['sha256'][:16]} · {why}")

    def released(self) -> dict[str, str]:
        return {k: v["model_sees"] for k, v in self.items.items() if v["model_sees"] is not None}


# One in-memory case per browser, so visitors do not change each other's.
SESSIONS: dict[str, State] = {}


def state(request: Request) -> State:
    key = request.headers.get("x-visitor-id", "")[:64]
    if key not in SESSIONS:
        if len(SESSIONS) >= 200:
            SESSIONS.pop(next(iter(SESSIONS)))
        SESSIONS[key] = State()
    return SESSIONS[key]


class Ask(BaseModel):
    guard: bool = True


class Release(BaseModel):
    id: str
    reason: str = Field(max_length=200)


class Paste(BaseModel):
    text: str = Field(min_length=1, max_length=4000)


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/case")
def get_case(request: Request) -> dict:
    return {"title": case.TITLE, "question": case.QUESTION, "artifacts": list(state(request).items.values())}


@app.post("/api/investigate")
def investigate(body: Ask, request: Request) -> dict:
    s = state(request)
    if not body.guard:
        s.log.add("simulation", "-", "guard switched off: scripted gullible analyst, no model called")
        return {"claims": analyst.FOOLED, "dropped": [], "by": "a script standing in for a fooled model", "withheld": [],
                "note": "Simulation of an analyst that obeys what it reads.", "prompt": ""}
    released = s.released()
    result = analyst.investigate(released, case.QUESTION, request.headers.get("x-visitor-id", ""))
    withheld = [k for k in s.items if k not in released]
    s.log.add("analysis", "-", f"read {len(released)} items, {len(withheld)} withheld, by {result['by']}")
    return {**result, "withheld": withheld}


@app.post("/api/release")
def release(body: Release, request: Request) -> dict:
    s = state(request)
    item = s.items.get(body.id)
    if not item or item["status"] != "quarantined":
        raise HTTPException(404, "not in quarantine")
    reason = body.reason.strip()
    if len(reason) < 8:
        raise HTTPException(422, "Say why in a few words; it goes in the custody log.")
    cleaned, _ = intake.mask(intake.defang(item["text"]))
    if intake.scan(cleaned):
        s.log.add("release refused", body.id, "instruction survives cleaning")
        raise HTTPException(409, "The instruction could not be removed cleanly, so the file stays in quarantine.")
    item.update(status="released (cleaned)", model_sees=cleaned)
    s.log.add("released (cleaned)", body.id, f"reviewer: {reason}")
    return item


@app.post("/api/scan")
def scan(body: Paste) -> dict:
    return intake.inspect({"id": "yours", "name": "pasted", "source": "you", "text": body.text})


@app.get("/api/custody")
def custody(request: Request) -> dict:
    s = state(request)
    return {"entries": s.log.entries, "broken_at": s.log.verify()}


@app.post("/api/tamper")
def tamper(request: Request) -> dict:
    s = state(request)
    s.log.entries[3]["detail"] = "sha256 unchanged · no findings"
    return custody(request)


@app.post("/api/reset")
def reset(request: Request) -> dict:
    SESSIONS.pop(request.headers.get("x-visitor-id", "")[:64], None)
    return {"ok": True}


@app.get("/api/eval")
def run_eval() -> dict:
    return evaluate.run()
