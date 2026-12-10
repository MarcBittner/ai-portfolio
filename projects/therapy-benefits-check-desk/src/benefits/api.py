"""FastAPI service and one-page UI. State is in memory."""

from __future__ import annotations

import time
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from benefits import __version__, evaluate, extract, llm, model
from benefits.data import BY_ID, CASES

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="therapy-benefits-check-desk", version=__version__)
_runs: dict[str, dict] = {}
_filed: list[dict] = []
_count = 0


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "cases": len(CASES), "gateway": llm.configured()}


@app.get("/api/cases")
def cases() -> list[dict]:
    return [{k: c[k] for k in ("id", "title", "blurb", "card", "page", "intake")} for c in CASES]


class RunReq(BaseModel):
    case: str = ""
    card: str = Field("", max_length=2000)
    page: str = Field("", max_length=3000)
    intake: str = Field("", max_length=1000)
    use_model: bool = False


@app.post("/api/run")
def run(req: RunReq, request: Request) -> dict:
    global _count
    if req.case:
        if req.case not in BY_ID:
            raise HTTPException(404, "unknown case")
        case = BY_ID[req.case]
    else:
        case = {"id": "your-text", "card": req.card, "page": req.page, "intake": req.intake}
    fields = extract.read_v2(case)
    second = None
    if req.use_model:
        fwd = request.headers.get("x-forwarded-for", "")
        visitor = fwd.split(",")[0].strip() or (request.client.host if request.client else "")
        second = model.second_read(case, fields, visitor)
    _count += 1
    out = {"id": f"r{_count}", "case": case["id"], "fields": fields, "model": second,
           "threshold": extract.THRESHOLD, "filed": False, **extract.decide(fields, case)}
    _runs[out["id"]] = {"out": out, "source": case}
    if len(_runs) > 200:
        _runs.pop(next(iter(_runs)))
    return out


def _run(rid: str) -> dict:
    if rid not in _runs:
        raise HTTPException(404, "unknown run")
    return _runs[rid]


class Confirm(BaseModel):
    run: str
    field: str
    value: str = Field(min_length=1, max_length=80)


@app.post("/api/confirm")
def confirm(req: Confirm) -> dict:
    r = _run(req.run)
    out = r["out"]
    if out["filed"]:
        raise HTTPException(409, "already filed")
    field = next((f for f in out["fields"] if f["name"] == req.field), None)
    if not field:
        raise HTTPException(404, "unknown field")
    field.update(value=req.value.strip(), confidence=1.0, reason="confirmed by a person")
    out.update(extract.decide(out["fields"], r["source"]))
    return out


class FileReq(BaseModel):
    run: str


@app.post("/api/file")
def file(req: FileReq) -> dict:
    out = _run(req.run)["out"]
    if out["filed"]:
        raise HTTPException(409, "already filed")
    if out["route"] != "file":
        raise HTTPException(409, "open questions: a person has to answer them before this can be filed")
    out["filed"] = True
    person = [f["label"] for f in out["fields"] if f["reason"] == "confirmed by a person"]
    _filed.append({"at": time.strftime("%H:%M:%S UTC", time.gmtime()), "case": out["case"],
                   "confirmed_by_person": person, "simulated": True})
    del _filed[:-50]
    return out


@app.get("/api/filed")
def filed() -> list[dict]:
    return _filed


@app.get("/api/eval")
def get_eval() -> dict:
    return evaluate.run()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
