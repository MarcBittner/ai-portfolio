from collections import OrderedDict
from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import domain, evaluate, kit

app = FastAPI(title=domain.META["title"])
STATIC = Path(__file__).parent / "static"
PROPOSALS: OrderedDict[str, dict] = OrderedDict()
AUDIT: list[dict] = []


class InIn(BaseModel):
    inp: dict


class ProposeIn(InIn):
    use_model: bool = True


class CheckIn(InIn):
    proposal: dict


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[-1].strip() or (request.client.host if request.client else "")


def _keep(result: dict) -> dict:
    pid = uuid4().hex[:8]
    PROPOSALS[pid] = result
    while len(PROPOSALS) > 200:
        PROPOSALS.popitem(last=False)
    return {**result, "id": pid}


def _clean(inp: dict) -> dict:
    try:
        return domain.normalize(inp)
    except (KeyError, ValueError, TypeError) as exc:
        raise HTTPException(422, f"bad input: {exc}") from exc


@app.get("/health")
def health():
    return {"ok": True, "gateway_configured": kit.available()}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/meta")
def meta():
    return {**domain.META, "scenarios": domain.SCENARIOS, "fields": domain.FIELDS,
            "risky": domain.RISKY}


@app.get("/api/board")
def board():
    return {"sites": domain.board()}


@app.post("/api/analyze")
def analyze(body: InIn):
    return domain.analyze(_clean(body.inp))


@app.post("/api/propose")
def propose(body: ProposeIn, request: Request):
    return _keep(kit.propose(_clean(body.inp), body.use_model, _visitor(request)))


@app.post("/api/check")
def check(body: CheckIn):
    prop = domain.parse(body.proposal, _clean(body.inp), strict=False)
    if prop is None:
        raise HTTPException(422, "unreadable change")
    res = kit.judge(_clean(body.inp), prop)
    return _keep({**res, "source": "person", "tier": "-", "label": "manual change", "tries": 0,
                  "note": "Typed in by a person."})


@app.post("/api/approve/{pid}")
def approve(pid: str):
    result = PROPOSALS.get(pid)
    if result is None:
        raise HTTPException(404, "unknown or expired proposal")
    if result["verdict"] != "passed":
        raise HTTPException(409, "blocked changes cannot be approved: "
                            + "; ".join(c["detail"] for c in result["checks"] if not c["ok"]))
    entry = {"id": pid, "source": result["source"], "proposal": result["proposal"]}
    if entry not in AUDIT:
        AUDIT.append(entry)
        del AUDIT[:-50]
    return {"audit": AUDIT[-5:], "artifact": result["artifact"]}


@app.get("/api/eval")
def eval_report():
    return evaluate.run()
