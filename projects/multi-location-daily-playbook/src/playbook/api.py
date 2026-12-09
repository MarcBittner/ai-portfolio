from __future__ import annotations

import json
from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from pydantic import BaseModel

from playbook import __version__, brief, invoices, plan
from playbook.data import AS_OF, LOCATIONS, TOMORROW
from playbook.desk import Desk, DeskError
from playbook.evaluate import evaluate
from playbook.forecast import backtest, predict

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="multi-location-daily-playbook", version=__version__)
DESKS: OrderedDict[str, Desk] = OrderedDict()


class LocReq(BaseModel):
    loc: str


class DecideReq(BaseModel):
    id: str
    verdict: str


@app.exception_handler(DeskError)
def _desk_error(_, e: DeskError):
    return JSONResponse({"detail": e.reason}, status_code=e.status)


def desk(request: Request) -> Desk:
    sid = request.headers.get("x-session", "default")[:40]
    if sid not in DESKS:
        DESKS[sid] = Desk()
        while len(DESKS) > 50:
            DESKS.popitem(last=False)
    DESKS.move_to_end(sid)
    return DESKS[sid]


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (request.client.host if request.client else "")


def _loc(loc: str) -> str:
    if loc not in LOCATIONS:
        raise DeskError(404, "unknown location")
    return loc


@app.get("/health")
def health():
    return {"ok": True, "version": __version__}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/state")
def state(request: Request):
    d = desk(request)
    return {"as_of": str(AS_OF), "tomorrow": str(TOMORROW),
            "locations": {k: v["name"] for k, v in LOCATIONS.items()},
            "decisions": list(d.decisions.values()), "taken": d.taken, "closed": d.revealed}


@app.post("/api/reset")
def reset(request: Request):
    DESKS[request.headers.get("x-session", "default")[:40]] = Desk()
    return {"ok": True}


@app.get("/api/forecast")
def forecast():
    rows = []
    for k, L in LOCATIONS.items():
        f = predict(k, TOMORROW)
        rows.append({"loc": k, "name": L["name"], **f, "staffing": plan.staffing(k, f["covers"]),
                     "orders": plan.orders(k, f["covers"])})
    return {"rows": rows, "backtest": backtest()}


@app.get("/api/invoices")
def inv(second_pass: bool = True):
    res = invoices.run(second_pass)
    return {"lines": res, "raised": len(invoices.run(False)), "real": len(invoices.run(True))}


@app.post("/api/brief")
def brief_(req: LocReq, request: Request):
    out = brief.write(_loc(req.loc), _visitor(request))
    desk(request).log("template" if out["tier"] == "offline" else "model", f"brief:{req.loc}")
    return out


@app.post("/api/decide")
def decide(req: DecideReq, request: Request):
    d = desk(request)
    d.decide(req.id, req.verdict)
    return {"taken": d.taken}


@app.post("/api/close-day")
def close_day(request: Request):
    return desk(request).close_day()


@app.get("/api/audit")
def audit(request: Request):
    d = desk(request)
    return {"entries": d.audit, "chain_ok": d.verify_chain()}


@app.get("/api/eval")
def eval_():
    return evaluate()


@app.get("/api/eval.json", include_in_schema=False)
def eval_json():
    return PlainTextResponse(json.dumps(evaluate(), indent=2))
