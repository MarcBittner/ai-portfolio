import base64
import binascii
import os
from functools import lru_cache
from pathlib import Path
from threading import BoundedSemaphore

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import ideas, mine, xlsx
from .table import OPS, Table

WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
SAMPLE = Path(__file__).with_name("sample.xlsx")
MAX_FILE = 2_000_000
MAX_BODY = 3_000_000
SHOWN = 300
large = BoundedSemaphore(1)  # one visitor's workbook at a time keeps the memory flat

app = FastAPI(title="Spreadsheet override rules", docs_url=None, redoc_url=None, openapi_url=None)


class RuleIn(BaseModel):
    target: str = Field(max_length=200)
    when: list[tuple[str, str, str | int | float]] = Field(min_length=1, max_length=4)
    effect: str
    value: str | int | float


class Ask(BaseModel):
    """The page keeps the work and sends all of it each time. The server keeps nothing."""
    file: str | None = None
    sheet: str | None = None
    rules: list[RuleIn] = Field([], max_length=30)
    rule: RuleIn | None = None
    inputs: dict[str, str | int | float | None] = {}


@app.middleware("http")
async def headers(request: Request, call_next):
    if request.method == "POST" and "content-length" not in request.headers:
        return JSONResponse({"detail": "Send the request with its length."}, 411)
    if int(request.headers.get("content-length") or 0) > MAX_BODY:
        return JSONResponse({"detail": "The workbook is larger than 2 MB. Send only the sheet and its lists."}, 413)
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "private, no-store"
    elif not request.url.path.startswith("/assets/"):
        response.headers["Cache-Control"] = "no-cache"
    return response


@app.exception_handler(RequestValidationError)
async def bad_request(_, error):
    first = error.errors()[0]
    if first["type"].startswith(("int", "float", "finite", "json")):
        return JSONResponse({"detail": "A value is not a number a sheet can hold."}, 422)
    return JSONResponse({"detail": f"{first['loc'][-1]}: {first['msg'].replace('Input', 'the value')}."}, 422)


@app.exception_handler(Exception)
async def broken(_, error):
    return JSONResponse({"detail": "The server could not work this out. Your work is still on this page."}, 500)


@app.exception_handler(ValueError)
async def refused(_, error):
    return JSONResponse({"detail": str(error)}, 422)


@lru_cache(maxsize=2)
def sample_table(sheet):
    return Table(xlsx.read(SAMPLE.read_bytes()), sheet)


def with_table(ask, work):
    if ask.file is None:
        return work(sample_table(ask.sheet))
    with large:
        try:
            data = base64.b64decode(ask.file, validate=True)
        except (binascii.Error, ValueError):
            raise ValueError("The file did not arrive whole. Choose it again.") from None
        if len(data) > MAX_FILE:
            raise ValueError("The workbook is larger than 2 MB. Send only the sheet and its lists.")
        return work(Table(xlsx.read(data), ask.sheet))


def rules_of(ask):
    return [ideas.rule_of(r.model_dump()) for r in ask.rules]


def shown_answers(listed):
    return [{"label": label, "rule": r.as_dict(), "words": mine.words(r)} for label, r in listed]


def shown_rule(m):
    return {"rule": m["rule"].as_dict(), "words": mine.words(m["rule"]), "at": m["at"], "fixes": m["fixes"],
            "breaks": m["breaks"], "against": m["against"], "gap": m["gap"],
            "twins": [{"rule": t.as_dict(), "words": mine.words(t)} for t in m["twins"]]}


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/sample-workbook")
def sample_workbook():
    kind = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    return Response(SAMPLE.read_bytes(), media_type=kind,
                    headers={"Content-Disposition": 'attachment; filename="quotes.xlsx"'})


@app.post("/api/study")
def study(ask: Ask):
    def work(t):
        rules = rules_of(ask)
        t.check_rules(rules)
        first, now = t.replay([]), t.replay(rules)
        typed = {(o["row"], o["column"]): o["formula"] for o in t.overrides()}
        rows = sorted({r for r, _ in typed} | {w["row"] for w in now["wrong"]})
        suggestions = mine.suggest(t, rules)
        # The page links to some rows of each suggestion, so these are sent also when the sheet is long.
        linked = {r for m in suggestions for r in (*m["fixes"][:3], *m["against"][:6])}
        listed = sorted({*rows[:SHOWN], *t.rows[:max(0, SHOWN - len(rows))], *linked})
        money = {c: sum(abs(g["kept"] - g["app"]) for w in first["wrong"] for g in w["gaps"] if g["column"] == c
                        and isinstance(g["kept"], (int, float)) and isinstance(g["app"], (int, float))) for c in t.model}
        return {
            "sheet": t.sheet.name, "sheets": list(t.sheets), "head": t.head, "total": len(t.rows), "typed": len(typed),
            "proof": t.proof, "unread": t.unread,
            "columns": [{"title": c, "letter": t.letters[c], "formula": f"={t.model[c][1]}" if c in t.model else None}
                        for c in t.letters],
            "rows": [{"row": r, "cells": [t.kept(c, r) for c in t.letters]} for r in listed],
            "overrides": [{"row": r, "column": c, "formula": f} for (r, c), f in typed.items()],
            "before": first["right"], "right": now["right"], "wrong": now["wrong"], "both": now["both"],
            "off": {c: v for c, v in money.items() if v},
            "rules": [{**r.as_dict(), "words": mine.words(r), "used": n} for r, n in zip(rules, now["used"], strict=True)],
            "suggestions": [shown_rule(m) for m in suggestions], "ops": OPS,
            "questions": [{**q, "answers": shown_answers(q["answers"])} for q in mine.questions(t, rules)],
            "model": bool(os.environ.get("LLM_GATEWAY_URL")),
        }
    return with_table(ask, work)


@app.post("/api/add")
def add(ask: Ask):
    if ask.rule is None:
        raise ValueError("Send the rule to add.")

    def work(t):
        rules, rule = rules_of(ask), ideas.rule_of(ask.rule.model_dump())
        t.check_rules([*rules, rule])
        if rule in rules:
            raise ValueError("This rule is already in the app.")
        placed = mine.place(t, rules, rule)
        below = [r for r in rules[placed["at"]:] if r.target == rule.target and t.hits(r) & t.hits(rule)]
        wider = [r for r in rules[placed["at"]:] if r.target == rule.target and set(r.when) < set(rule.when)]
        note = None
        if below:
            note = f"Placed above \"{mine.words(below[0])}\", because the sheet shows that it wins where both apply."
        elif wider:
            note = f"Placed above \"{mine.words(wider[0])}\", because it is made for a narrower case."
        return {"rules": [r.as_dict() for r in placed["rules"]], "note": note}
    return with_table(ask, work)


@app.post("/api/ideas")
def model_ideas(ask: Ask):
    if not os.environ.get("LLM_GATEWAY_URL"):
        return ideas.NO_MODEL

    def facts(t):
        rules = rules_of(ask)
        t.check_rules(rules)
        return ideas.facts(t, rules)

    def judge(t):
        out = ideas.judge(t, rules_of(ask), *answer)
        return {**out, "kept": [shown_rule(m) for m in out["kept"]]}
    # The model is asked between two readings of the workbook, so a slow one holds up nobody else.
    answer = ideas.consult(with_table(ask, facts))
    return with_table(ask, judge) if answer else ideas.NO_ANSWER


@app.post("/api/try")
def try_app(ask: Ask):
    def work(t):
        rules = rules_of(ask)
        t.check_rules(rules)
        missing = [c for c in needed(t, rules) if ask.inputs.get(c) in (None, "")]
        if missing:
            raise ValueError(f"Fill in {', '.join(missing)}.")
        numeric = {c for c in needed(t, rules) if t.is_number(c)}
        typed = {}
        for c in needed(t, rules):
            v = ask.inputs[c]
            if c in numeric:
                try:
                    v = float(str(v).replace(",", ""))
                except ValueError:
                    raise ValueError(f"{c} must be a number.") from None
                if not abs(v) <= 1e12:
                    raise ValueError(f"{c} must be a number.")
                v = int(v) if v.is_integer() else v
            typed[c] = v
        made, trace = t.run(typed.get, rules, t.rows[-1] + 1)
        steps = []
        for s in trace:
            # A wider rule under a narrower one is no conflict: the narrow one was written to replace it there.
            s["also"] = [i for i in s["also"] if not set(rules[i].when) < set(rules[s["rule"]].when)]
            meet = [r for r in t.rows if all(r in t.hits(rules[i]) for i in [s["rule"], *s["also"]])]
            steps.append({**s, "words": mine.words(rules[s["rule"]]), "others": [mine.words(rules[i]) for i in s["also"]],
                          "seen": len(meet), "answers": shown_answers(
                              mine.answers(rules[s["rule"]], rules[s["also"][0]]) if s["also"] and not meet else [])})
        return {"values": [{"column": c, "value": made[c]} for c in t.model], "steps": steps}
    return with_table(ask, work)


@app.post("/api/form")
def form(ask: Ask):
    """The fields the new app needs: the inputs its formulas and rules look at, with the choices the sheet knows."""
    def work(t):
        rules = rules_of(ask)
        t.check_rules(rules)
        fields = []
        for c in needed(t, rules):
            values = [v for r in t.rows if (v := t.kept(c, r)) not in (None, "")]
            choices = sorted({str(v) for v in values})
            fields.append({"column": c, "number": t.is_number(c), "last": values[-1] if values else "",
                           "choices": choices if not t.is_number(c) and len(choices) <= 60 else []})
        return {"fields": fields}
    return with_table(ask, work)


def needed(t, rules):
    used = set().union(*(t.depends(c) for c in t.model), {w[0] for r in rules for w in r.when})
    return [c for c in t.letters if c in used and c not in t.model]


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
