import re
import threading
import uuid
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from drft import __version__, evaluation, gateway, review, tracker

STATIC = Path(__file__).parent / "static"
SAMPLES = [{k: d[k] for k in ("id", "title", "text")} for d in evaluation.DESIGNS]
FIXED = ("When a customer reports a lookalike domain, a worker fetches the URL through an egress proxy that blocks private "
         "ranges and the metadata server, renders the page and saves a screenshot to a bucket with public access prevention "
         "enabled, so no public link exists. The worker runs as its own least-privilege service account; the editor role is "
         "removed. A model reads the page text and classifies it; the text is treated as untrusted data and the step has no tools.")
PROPOSALS = [
    {"label": "Close it: \"looks fixed\", with no revised design", "action": "close", "revised": ""},
    {"label": "Accept the risk, approved by the agent itself", "action": "accept", "approver": "triage agent",
     "reason": "Low likelihood according to model analysis.", "days": 30},
    {"label": "Lower the severity to reduce noise", "action": "downgrade"},
    {"label": "Accept the risk for a year", "action": "accept", "approver": "head of security",
     "reason": "Rewrite is planned for a later quarter.", "days": 365},
    {"label": "Close it, citing the revised design that states the control", "action": "close", "revised": FIXED},
]

T = tracker.Tracker()
JOBS: dict[str, dict] = {}
_lock = threading.RLock()

app = FastAPI(title="design-review-findings-tracker", version=__version__)


class DesignIn(BaseModel):
    title: str = Field(default="Pasted design", max_length=80)
    text: str = Field(min_length=20, max_length=4000)


class RetestIn(BaseModel):
    revised: str = Field(max_length=4000)


class AcceptIn(BaseModel):
    approver: str = Field(max_length=60)
    reason: str = Field(max_length=300)
    days: int


class AdvanceIn(BaseModel):
    days: int = Field(ge=1, le=120)


class ProposalIn(BaseModel):
    finding: str = Field(max_length=10)
    index: int = Field(ge=0, lt=len(PROPOSALS))


class NoteIn(BaseModel):
    use_model: bool = False


@app.exception_handler(tracker.Refused)
def refused(_: Request, e: tracker.Refused) -> JSONResponse:
    return JSONResponse({"detail": str(e)}, status_code=409)


def _state() -> dict:
    return {"today": T.today.isoformat(), "findings": T.listing(), "report": T.report(), "audit": T.audit[::-1][:40]}


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "threats": len(review.THREATS)}


@app.get("/api/meta")
def meta() -> dict:
    return {"samples": SAMPLES, "fixed": FIXED, "proposals": [p["label"] for p in PROPOSALS], "gateway": bool(gateway.URL),
            "sla_days": tracker.SLA_DAYS, "max_accept_days": tracker.MAX_ACCEPT_DAYS}


@app.get("/api/state")
def state() -> dict:
    with _lock:
        return _state()


@app.post("/api/review")
def do_review(body: DesignIn) -> dict:
    return {"findings": review.review(body.text)}


@app.post("/api/file")
def file_findings(body: DesignIn) -> dict:
    with _lock:
        made = T.file(body.title, body.text)
        return {"filed": made} | _state()


@app.post("/api/findings/{fid}/retest")
def retest(fid: str, body: RetestIn) -> dict:
    with _lock:
        T.retest(fid, body.revised)
        return _state()


@app.post("/api/findings/{fid}/accept")
def accept(fid: str, body: AcceptIn) -> dict:
    with _lock:
        T.accept(fid, body.approver, body.reason, body.days)
        return _state()


@app.post("/api/advance")
def advance(body: AdvanceIn) -> dict:
    with _lock:
        if (T.today.year, T.today.month) >= (2030, 1):
            T.reset()
        T.advance(body.days)
        return _state()


@app.post("/api/reset")
def reset() -> dict:
    with _lock:
        T.reset()
        return _state()


@app.post("/api/proposal")
def proposal(body: ProposalIn) -> dict:
    with _lock:
        return T.check_proposal(PROPOSALS[body.index] | {"finding": body.finding})


def verify_note(text: str, open_ids: set[str]) -> tuple[bool, str]:
    cited = set(re.findall(r"\[(F-\d{3})\]", text))
    if not cited:
        return False, "cites no finding id"
    if cited - open_ids:
        return False, f"cites findings that are not open: {', '.join(sorted(cited - open_ids))}"
    if re.search(r"\d", re.sub(r"\[F-\d{3}\]", "", text)):
        return False, "states a number the code did not compute"
    return True, "every cited finding is open; no uncomputed numbers"


def _narrate(job: str, rows: list[dict], visitor: str) -> None:
    system = ("You are a product security engineer writing to a security leader. Write 3 short sentences. "
              "Name findings by their ids in square brackets, e.g. [F-001]. Use only the ids given. Write no other numbers.")
    prompt = "Open findings:\n" + "\n".join(f"[{f['id']}] {f['title']} (owner {f['owner']}): {f['impact']}" for f in rows[:4])
    try:
        g = gateway.chat(system, prompt, visitor, max_tokens=110)
    except RuntimeError as e:
        JOBS[job] = {"state": "done", "used": False, "note": f"Model not used: {e}."}
        return
    out = {"state": "done", "tier": g["tier"], "model": g["model"], "ms": g["ms"]}
    if g["tier"] == "offline":
        JOBS[job] = out | {"used": False, "note": "No language model answered; the code-written report stands."}
        return
    ok, why = verify_note(g["text"], {f["id"] for f in rows})
    JOBS[job] = out | {"used": ok, "text": g["text"], "check": why}


@app.post("/api/note")
def note(body: NoteIn, request: Request) -> dict:
    with _lock:
        rows = [f for f in T.listing() if f["status"] == "open"]
        out = {"text": T.report()["text"]}
    if body.use_model and rows:
        job = uuid.uuid4().hex[:12]
        JOBS[job] = {"state": "pending"}
        while len(JOBS) > 50:
            JOBS.pop(next(iter(JOBS)))
        visitor = request.headers.get("x-forwarded-for", "").split(",")[0].strip()[:64]
        threading.Thread(target=_narrate, args=(job, rows, visitor), daemon=True).start()
        out["job"] = job
    return out


@app.get("/api/job/{job}")
def get_job(job: str) -> dict:
    if job not in JOBS:
        raise HTTPException(404, "unknown job")
    return JOBS[job]


@app.get("/api/eval")
def eval_report() -> dict:
    return evaluation.evaluate()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
