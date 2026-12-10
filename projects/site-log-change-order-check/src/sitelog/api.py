from collections import OrderedDict
from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import check, evals, reader
from .data import SITES

app = FastAPI(title="site-log-change-order-check")
STATIC = Path(__file__).parent / "static"
RESULTS: OrderedDict[str, dict] = OrderedDict()
MIN_REASON = 15


class CheckIn(BaseModel):
    change_order: str = Field(max_length=8000)
    daily_log: str = Field(max_length=20000)
    use_model: bool = True


class DecideIn(BaseModel):
    id: str
    action: str
    name: str = Field(default="", max_length=60)
    reason: str = Field(default="", max_length=300)


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (request.client.host if request.client else "")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/sites")
def sites():
    return {"sites": [{"id": k, **v} for k, v in SITES.items()], "checks": check.CHECKS}


@app.get("/api/portfolio")
def portfolio():
    out = []
    for key, site in SITES.items():
        r = check.run(site["change_order"], site["daily_log"], use_model=False)
        out.append(
            {
                "id": key,
                "title": site["title"],
                "decision": r["decision"],
                "findings": len(r["findings"]),
                "unwritten_cents": r["unwritten_cents"],
                "unsupported_cents": r["unsupported_cents"],
            }
        )
    out.sort(key=lambda s: -(s["unwritten_cents"] + s["unsupported_cents"]))
    return {"sites": out}


@app.post("/api/check")
def run_check(body: CheckIn, request: Request):
    try:
        result = check.run(body.change_order, body.daily_log, body.use_model, _visitor(request))
    except reader.ParseError as e:
        raise HTTPException(422, str(e)) from e
    result["id"] = uuid4().hex[:12]
    RESULTS[result["id"]] = {"result": result, "signed": None}
    while len(RESULTS) > 200:
        RESULTS.popitem(last=False)
    return result


@app.post("/api/decide")
def decide(body: DecideIn):
    held = RESULTS.get(body.id)
    if not held:
        raise HTTPException(404, "unknown check: run it again")
    if body.action not in ("approve", "send_back"):
        raise HTTPException(422, "action must be approve or send_back")
    if not body.name.strip():
        raise HTTPException(422, "a name is needed")
    if held["signed"]:
        raise HTTPException(409, "already signed")
    blocked = held["result"]["decision"] == "hold"
    if body.action == "approve" and blocked and len(body.reason.strip()) < MIN_REASON:
        raise HTTPException(409, f"quantities do not match; approving anyway needs a reason of {MIN_REASON}+ characters")
    held["signed"] = {
        "action": body.action,
        "by": body.name.strip(),
        "reason": body.reason.strip(),
        "override": body.action == "approve" and blocked,
        "findings": len(held["result"]["findings"]),
    }
    return held["signed"]


@app.get("/api/eval")
def eval_(disable: str = ""):
    return evals.run(tuple(d for d in disable.split(",") if d in check.CHECKS))
