import functools
import re
import secrets
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import answer, db, judge

STATIC = Path(__file__).parent / "static"
WORD = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
COOKIE = "visitor"

app = FastAPI(title="Client rule check", docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/static", StaticFiles(directory=STATIC), name="static")
facts = judge.load_facts()
counts = functools.cache(judge.count)


class Check(BaseModel):
    ticked: list[str] = Field(max_length=20)


class Approval(BaseModel):
    number: str = Field(max_length=20)
    choice: Literal["accept", "wording", "later"]
    name: str = Field(max_length=60)
    reason: str = Field(max_length=300)
    by: str | None = Field(default=None, max_length=10)


@app.exception_handler(RequestValidationError)
async def unreadable(request: Request, exc: RequestValidationError):
    return JSONResponse({"detail": "Something typed or sent is too long or in the wrong form."}, status_code=422)


@app.middleware("http")
async def headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Content-Security-Policy"] = "default-src 'self'; frame-ancestors 'self'"
    return response


def _sid(request: Request, response: Response) -> str:
    sid = request.cookies.get(COOKIE, "")
    if not re.fullmatch(r"[\w-]{20,40}", sid):
        sid = secrets.token_urlsafe(18)
        response.set_cookie(COOKIE, sid, httponly=True, samesite="lax", max_age=86400)
    return sid


def _fresh() -> dict:
    return {"ticked": facts["ticked"], "ran": False, "change": "", "moved": [], "approvals": {}, "notice": ""}


def _result(state: dict) -> dict | None:
    return judge.run(judge.client_paragraphs(), facts, state["ticked"]) if state["ran"] else None


def _view(state: dict) -> dict:
    result = _result(state)
    table = answer.supplier_table(result, facts) if result else []
    if result:
        for rule in result["rules"]:
            rule["line"] = answer.line(rule, state["approvals"].get(rule["number"]))
            rule["proposed"] = answer.proposed(rule)
    return {
        "today": judge.nice(facts["today"]), "today_iso": facts["today"],
        "suppliers": [{"id": k, "name": s["name"], "holds": s["holds"], "without": s["without"], "locked": s["locked"]}
                      for k, s in facts["suppliers"].items()],
        "ticked": state["ticked"], "result": result, "change": state["change"], "moved": state["moved"],
        "approvals": state["approvals"], "notice": state["notice"], "suppliers_table": table,
        "start_with": answer.start_with(result, facts, table) if result else "",
        "open_lines": answer.open_numbers(result, state["approvals"]) if result else [],
        "counts": counts(),
    }


def _tally(summary: dict) -> str:
    parts = [f"{summary['met']} met", f"{summary['not_met']} not met", f"{summary['old_proof']} proof too old"]
    if summary["cannot_tell"]:
        parts.append(f"{summary['cannot_tell']} to read yourself")
    return ", ".join(parts)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def page():
    return FileResponse(STATIC / "index.html")


@app.get("/client-rules.docx")
def client_file():
    return FileResponse(judge.RULES_FILE, media_type=WORD, filename="client-security-rules.docx")


@app.get("/api/state")
def state(request: Request, response: Response):
    return _view(db.load(_sid(request, response)) or _fresh())


@app.post("/api/check")
def check(body: Check, request: Request, response: Response):
    sid = _sid(request, response)
    unknown = [k for k in body.ticked if k not in facts["suppliers"]]
    if unknown:
        raise HTTPException(422, "One of the ticked suppliers is not on the list.")
    old = db.load(sid) or _fresh()
    before = _result(old)
    new = {**old, "ran": True, "ticked": judge.ticked_suppliers(facts, body.ticked), "change": "", "moved": [],
           "notice": ""}
    after = _result(new)
    if before and old["ticked"] != new["ticked"]:
        new["change"] = f"Before: {_tally(before['summary'])}. Now: {_tally(after['summary'])}."
        was = {r["number"]: r["status"] for r in before["rules"]}
        words = {"met": "met", "not_met": "not met", "old_proof": "proof too old", "cannot_tell": "read it yourself"}
        new["moved"] = [f"{r['number']} {r['title']}: {words[was[r['number']]]}, now {words[r['status']]}"
                        for r in after["rules"] if was.get(r["number"], r["status"]) != r["status"]]
        if old["approvals"]:
            new["approvals"] = {}
            new["notice"] = "The suppliers changed, so your approvals were taken back. Please decide again."
    db.save(sid, new)
    return _view(new)


@app.post("/api/approve")
def approve(body: Approval, request: Request, response: Response):
    sid = _sid(request, response)
    current = db.load(sid) or _fresh()
    result = _result(current)
    rule = next((r for r in result["rules"] if r["number"] == body.number), None) if result else None
    if not rule or rule["status"] == judge.MET:
        raise HTTPException(409, "This line is not open. Press Check the rules first.")
    name, reason = body.name.strip(), body.reason.strip()
    if not name or not reason:
        raise HTTPException(422, "Write your name and a reason.")
    if body.choice == "accept" and rule["status"] in (judge.NOT_MET, judge.OLD):
        raise HTTPException(409, "Accept cannot be chosen for a rule that is not met or whose proof is too old.")
    if body.choice == "wording" and not rule["wording"]:
        raise HTTPException(409, "There is no true wording to offer for this rule.")
    by = None
    if body.choice == "later":
        try:
            late = judge.day(body.by or "") <= judge.day(facts["today"])
        except ValueError:
            late = True
        if late:
            raise HTTPException(422, "Give a date after today by which the rule can be accepted.")
        by = body.by
    current["approvals"][body.number] = {"choice": body.choice, "name": name, "reason": reason, "by": by}
    current["notice"] = ""
    db.save(sid, current)
    return _view(current)


@app.post("/api/reset")
def reset(request: Request, response: Response):
    db.forget(_sid(request, response))
    return _view(_fresh())


def _decided(request: Request, response: Response) -> tuple[dict, dict]:
    current = db.load(_sid(request, response)) or _fresh()
    result = _result(current)
    if not result or answer.open_numbers(result, current["approvals"]):
        raise HTTPException(409, "Decide every open line first.")
    return current, result


@app.get("/api/answer.docx")
def answer_file(request: Request, response: Response):
    current, result = _decided(request, response)
    return Response(answer.answer_docx(result, facts, current["approvals"]), media_type=WORD,
                    headers={"Content-Disposition": 'attachment; filename="answer-to-client.docx"'})


@app.get("/api/duties.csv")
def duties_file(request: Request, response: Response):
    current, result = _decided(request, response)
    return Response(answer.duties_csv(result, current["approvals"]), media_type="text/csv",
                    headers={"Content-Disposition": 'attachment; filename="duties.csv"'})
