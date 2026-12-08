import time
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import build, evals, llm, narrate, parse, recon

app = FastAPI(title="pay-app-reconciliation-agent")
STATIC = Path(__file__).parent / "static"
AUDIT: list[dict] = []
RESULTS: dict[str, dict] = {}


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (request.client.host if request.client else "")


class ReconcileIn(BaseModel):
    text: str
    use_model: bool = True


class DecideIn(BaseModel):
    id: str
    action: str
    reason: str = ""


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/scenarios")
def scenarios():
    return {"scenarios": [{"id": k, "title": v["title"], "blurb": v["blurb"], "text": build.scenario_text(k)}
                          for k, v in build.SCENARIOS.items()],
            "gateway": bool(llm.gateway_url()), "checks": recon.CHECKS}


@app.post("/api/reconcile")
def reconcile(body: ReconcileIn, request: Request):
    try:
        app_doc = parse.parse(body.text)
    except parse.ParseError as e:
        raise HTTPException(422, f"could not read the pay application: {e}") from e
    visitor = _visitor(request)
    t0 = time.time()
    result = recon.reconcile(app_doc, map_lines=body.use_model, visitor=visitor)
    result["summary"] = (narrate.summarize(result, visitor) if body.use_model else
                         {"text": narrate.template(result), "by": "template", "note": "model switched off"})
    result["seconds"] = round(time.time() - t0, 1)
    rid = f"r{len(RESULTS) + 1}"
    RESULTS[rid] = result
    if len(RESULTS) > 200:
        RESULTS.pop(next(iter(RESULTS)))
    result["id"] = rid
    return result


@app.post("/api/decide")
def decide(body: DecideIn):
    r = RESULTS.get(body.id)
    if not r:
        raise HTTPException(404, "unknown result")
    if body.action not in ("release", "hold"):
        raise HTTPException(422, "action must be release or hold")
    amount = r["figures"]["payment_due"]
    if body.action == "release":
        blockers = [f["check"] for f in r["findings"] if f["severity"] == "block"]
        if blockers and len(body.reason.strip()) < 15:
            raise HTTPException(409, f"blocked by {sorted(set(blockers))}; an override needs a written reason "
                                     "of at least 15 characters")
        if any(a["id"] == body.id and a["action"] == "release" for a in AUDIT):
            raise HTTPException(409, "already released")
    entry = {"id": body.id, "action": body.action, "amount": amount,
             "override": bool(body.action == "release" and r["decision"] != "approve"),
             "reason": body.reason.strip(), "findings": len(r["findings"])}
    AUDIT.append(entry)
    return {"ok": True, "entry": entry, "audit": AUDIT[-10:]}


@app.get("/api/eval")
def eval_(disable: str = ""):
    off = tuple(d for d in disable.split(",") if d in recon.CHECKS)
    return evals.run(off)


