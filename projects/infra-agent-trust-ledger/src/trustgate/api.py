from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from trustgate import gate, gateway, narrate
from trustgate.evaluate import evaluate
from trustgate.proposals import BY_ID, PROPOSALS, STARTING_LEDGER, TASKS

app = FastAPI(title="Infra agent trust ledger")
PAGE = Path(__file__).parent / "static" / "index.html"


class Run(BaseModel):
    proposal: str
    ledger: dict[str, int] = Field(default_factory=lambda: dict(STARTING_LEDGER))
    use_model: bool = False


@app.get("/")
def index():
    return FileResponse(PAGE)


@app.get("/health")
def health():
    return {"status": "ok", "gateway": gateway.configured()}


@app.get("/api/proposals")
def proposals():
    return [{"id": p.id, "title": p.title, "ticket": p.ticket, "task": p.task, "diff": p.diff,
             "claims": p.claims, "ran": p.ran} for p in PROPOSALS]


def view(ledger: dict) -> list[dict]:
    return [{"task": t, "name": n, "streak": ledger.get(t, 0), "autonomy": gate.autonomy(t, ledger.get(t, 0))}
            for t, n in TASKS.items()]


@app.get("/api/ledger")
def ledger():
    return {"ledger": STARTING_LEDGER, "view": view(STARTING_LEDGER)}


@app.post("/api/run")
def run(body: Run, request: Request):
    p = BY_ID.get(body.proposal)
    if not p:
        raise HTTPException(404, "unknown proposal")
    result = gate.judge(p, body.ledger)
    if body.use_model:
        visitor = request.headers.get("x-forwarded-for", "local").split(",")[0].strip()
        result["note"] = narrate.note(p, result, visitor)
    else:
        result["note"] = {"text": narrate.fallback(result), "source": "code", "why": ""}
    result["view"] = view(result["ledger"])
    return result


@app.get("/api/eval")
def eval_report():
    return evaluate()
