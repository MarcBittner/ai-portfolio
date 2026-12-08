import time
from datetime import date
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import db, evals, extract, llm, verify
from .data import LOAN, SCENARIOS

app = FastAPI(title="draw-request-work-verifier")
STATIC = Path(__file__).parent / "static"


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (request.client.host if request.client else "")


class VerifyIn(BaseModel):
    claimed: dict[str, int]
    report: str = Field(max_length=6000)
    request_date: str
    lien_waiver_signed: bool
    use_model: bool = True


class ReleaseIn(BaseModel):
    id: str
    mode: str = "verified"
    reason: str = ""


class EvalIn(BaseModel):
    disable: list[str] = []


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/scenarios")
def scenarios():
    return {"loan": LOAN, "gateway": bool(llm.gateway_url()), "checks": verify.CHECKS,
            "scenarios": [{"id": k, **v} for k, v in SCENARIOS.items()]}


@app.post("/api/verify")
def run_verify(body: VerifyIn, request: Request):
    if any(not 0 <= v <= 100 for v in body.claimed.values()):
        raise HTTPException(422, "claimed percents must be between 0 and 100")
    unknown = set(body.claimed) - {ln["id"] for ln in LOAN["lines"]}
    if unknown:
        raise HTTPException(422, f"unknown budget lines {sorted(unknown)}")
    try:
        date.fromisoformat(body.request_date)
    except ValueError as e:
        raise HTTPException(422, "request_date must be YYYY-MM-DD") from e
    inspected = extract.inspection_date(body.report)
    if inspected:
        try:
                date.fromisoformat(inspected)
        except ValueError:
            inspected = None
    t0 = time.time()
    ex = extract.extract(body.report, LOAN["lines"], body.use_model, _visitor(request))
    result = verify.verify(LOAN, body.claimed, ex, body.request_date, inspected, body.lien_waiver_signed)
    result["seconds"] = round(time.time() - t0, 1)
    result["model_answered"] = sorted({e["how"] for r in ex.values() for e in r["evidence"] if e["by"] == "model"})
    result["id"] = db.save_draw(LOAN["id"], result)
    return result


@app.post("/api/release")
def release(body: ReleaseIn):
    row = db.get_draw(body.id)
    if not row:
        raise HTTPException(404, "unknown draw")
    if body.mode not in ("verified", "claimed"):
        raise HTTPException(422, "mode must be verified or claimed")
    r = row["result"]
    blockers = sorted({f["check"] for f in r["findings"] if f["severity"] == "block"})
    needs_reason = body.mode == "claimed" or bool(blockers)
    if needs_reason and len(body.reason.strip()) < 15:
        why = "releasing the claimed amount" if body.mode == "claimed" else f"blocked by {blockers}"
        raise HTTPException(409, f"{why}: a written reason of at least 15 characters is required")
    amount = r["figures"]["net_release"] if body.mode == "verified" else r["figures"]["requested_net"]
    action = "release-override" if needs_reason else "release"
    if not db.release(body.id, action, amount, body.reason.strip()):
        raise HTTPException(409, "this draw was already released")
    return {"released": amount, "action": action}


@app.get("/api/audit")
def audit():
    return {"audit": db.audit()}


@app.post("/api/eval")
def run_eval(body: EvalIn):
    bad = set(body.disable) - set(verify.CHECKS)
    if bad:
        raise HTTPException(422, f"unknown checks {sorted(bad)}")
    return evals.run(frozenset(body.disable))


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


if (STATIC / "assets").is_dir():
    app.mount("/assets", StaticFiles(directory=STATIC / "assets"), name="assets")
