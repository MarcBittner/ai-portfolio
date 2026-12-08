from collections import deque
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import agent, evals, extract, llm
from .data import AREAS, generate

app = FastAPI(title="Contract variance agent")
WORLD = generate(7)
LINES = {line.id: line for line in WORLD.lines}
CLAUSES = {c.id: c for c in WORLD.clauses}
READINGS: dict[str, dict] = {}  # accepted model readings, used only by the model arm
AUDIT: deque = deque(maxlen=50)
STATIC = Path(__file__).parent / "static"


class LineRef(BaseModel):
    line: str


class ClauseText(BaseModel):
    kind: str
    text: str = Field(min_length=5, max_length=600)


class ClauseRef(BaseModel):
    clause: str


class Decision(BaseModel):
    line: str
    approve: bool


def visitor(request: Request) -> str:
    return request.headers.get("x-forwarded-for", "").split(",")[0].strip() or (
        request.client.host if request.client else ""
    )


def line_or_404(line_id: str):
    if line_id not in LINES:
        raise HTTPException(404, "unknown line")
    return LINES[line_id]


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/queue")
def queue():
    rows = agent.queue(WORLD)
    found = [r for r in rows if r["status"] == "opportunity"]
    return {
        "rows": rows,
        "areas": AREAS,
        "lines": len(WORLD.lines),
        "opportunities": len(found),
        "value": round(sum(r["variance"] for r in found), 2),
        "false_alarms_avoided": sum(1 for r in rows if r["status"] == "clear"),
    }


@app.post("/api/investigate")
def investigate(body: LineRef, request: Request):
    line = line_or_404(body.line)
    out = agent.investigate(WORLD, line, llm.chat, visitor=visitor(request))
    if out["result"]["status"] == "opportunity":
        out["memo"] = agent.memo(line, WORLD.terms[line.code].name, out["result"], llm.chat, visitor(request))
    return out


@app.post("/api/decide")
def decide(body: Decision):
    line = line_or_404(body.line)
    result = agent.assess(WORLD, line)
    if body.approve and result["status"] != "opportunity":
        raise HTTPException(409, "nothing validated to dispute on this line")
    entry = {
        "line": line.id,
        "decision": "approved (simulated filing)" if body.approve else "dismissed",
        "amount": result["variance"],
    }
    AUDIT.appendleft(entry)
    return {"audit": list(AUDIT)}


@app.post("/api/extract")
def extract_clause(body: ClauseText, request: Request):
    if body.kind not in extract.EXTRACTORS:
        raise HTTPException(422, "unknown extractor")
    rules = extract.by_rules(body.kind, body.text)
    reply = llm.chat(extract.SYSTEM, extract.prompt(body.kind, body.text), max_tokens=60, visitor=visitor(request))
    terms, why = extract.grounded(body.kind, body.text, reply["text"]) if reply["ok"] else (None, reply["label"])
    return {
        "rules": rules,
        "model": {"terms": terms, "check": why, "raw": reply["text"], "label": reply["label"], "tier": reply["tier"]},
    }


@app.get("/api/unread")
def unread():
    return [c.__dict__ for c in WORLD.clauses if extract.by_rules(c.kind, c.text) is None]


@app.post("/api/model-arm/read")
def model_read(body: ClauseRef, request: Request):
    clause = CLAUSES.get(body.clause)
    if clause is None:
        raise HTTPException(404, "unknown clause")
    got, how, _ = agent.read_with_model(clause, llm.chat, visitor(request))
    if got:
        READINGS[clause.id] = got
    t = WORLD.terms[clause.code]
    truth = {
        "base": {"rate": t.base},
        "amend": t.amend and {"rate": t.amend[0], "effective": t.amend[1]},
        "exception": {"rate": t.exception},
        "tier": t.tier and {"rate": t.tier[1], "min_qty": t.tier[0]},
    }[clause.kind]
    return {"clause": clause.id, "terms": got, "how": how, "correct": got == truth if got else None}


def summary(extra):
    s = evals.score_world(WORLD, "C", extra)
    return {
        "net": round(evals.net(s)),
        "found": sum(v["tp"] for v in s.values()),
        "false": sum(v["fp"] for v in s.values()),
        "missed": sum(v["fn"] for v in s.values()),
    }


@app.get("/api/model-arm/score")
def model_score():
    return {"rules_only": summary(None), "with_model": summary(READINGS), "clauses_read": len(READINGS)}


@app.get("/api/experiment")
def experiment():
    report = evals.experiment()
    return {**report, "gate_failures": evals.gate(report), "areas": AREAS}
