"""The page and its few routes. Nobody signs in; each browser gets its own copy of the data."""

import io
import os
import re
import zipfile
from collections import OrderedDict
from pathlib import Path
from typing import Literal

import uvicorn
from claimserver.core import DATA, Refusal, Store
from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse, HTMLResponse, Response
from pydantic import BaseModel, Field

from . import grading, instructions, recordings, replay, sheet

Way = Literal["one-file", "chapters", "chapters-and-program"]
PAGE = Path(__file__).parent / "static" / "index.html"
VISITORS: OrderedDict[str, Store] = OrderedDict()
MODEL_NAMES = {"claude-sonnet-5-6": "Claude Sonnet 5.6"}

app = FastAPI(title="Expense claim check", docs_url=None, redoc_url=None, openapi_url=None)


def visitor(key: str) -> Store:
    if not re.fullmatch(r"[a-z0-9]{16,40}", key):
        raise HTTPException(422, "Reload the page and try again.")
    if key not in VISITORS:
        VISITORS[key] = Store()
        while len(VISITORS) > 300:
            VISITORS.popitem(last=False)
    VISITORS.move_to_end(key)
    return VISITORS[key]


class Check(BaseModel):
    claim: str = Field(max_length=8)
    way: Way


class Yes(BaseModel):
    claim: str = Field(max_length=8)
    manager: str = Field(max_length=40)
    seen: str = Field(default="", max_length=64)


def known(store, cid):
    if cid not in store.claims:
        raise HTTPException(422, "There is no such claim.")
    return cid


def recorded(way, cid):
    run = recordings.first(way, cid)
    if run is None:
        raise HTTPException(409, "No run was recorded for this claim written this way.")
    return run


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/", response_class=HTMLResponse)
def page():
    return PAGE.read_text()


@app.get("/api/start")
def start():
    store = Store()
    claims = [{"claim": c, "label": f"{c}: {v['employee']}, {v['title']}", "title": v["title"], "employee": v["employee"],
               "receipts": [f"/receipts/{line['receipt']}" for line in v["lines"] if line["receipt"]],
               "lines": len(v["lines"])} for c, v in store.claims.items()]
    return {"claims": claims, "ways": instructions.WAYS}


@app.get("/receipts/{name}")
def receipt(name: str):
    if not re.fullmatch(r"C\d\d-\d\.webp", name) or not (DATA / "receipts" / name).is_file():
        raise HTTPException(404)
    return FileResponse(DATA / "receipts" / name, media_type="image/webp")


@app.post("/api/check")
async def check(body: Check, x_visitor: str = Header()):
    store = visitor(x_visitor)
    cid = known(store, body.claim)
    run = recorded(body.way, cid)
    claim = store.get_claim(cid)
    paid = store.payments.get(cid)
    # A paid claim takes no new decision, so this way's answer is shown from a scratch copy.
    target = Store() if paid else store
    summary = grading.summary(body.way)
    out = {"way": body.way, "claim": cid, "summary": summary, "under": under(summary), "how": replay.how(run),
           "same": same_note(), "date": run["date"], "model": MODEL_NAMES.get(run["model"], run["model"])}
    lines = recordings.decision(run)
    if lines is None:
        return {**out, "ok": False, "sheet": sheet.refused(claim, "Claude's run on this claim broke off before a decision.")}
    differs = await replay.replay(target, run)
    if differs:
        target.decisions.pop(cid, None)
        target.approvals.pop(cid, None)
        return {**out, "ok": False, "sheet": sheet.refused(
            claim, f"What the server answers now differs from the recorded run ({differs}), so no decision is shown.")}
    decided = target.decisions[cid]
    payable = target.payable(cid)
    return {**out, "ok": True, "payable_usd": payable, "approver": sheet.approver(claim),
            "sheet": sheet.render(claim, decided, payable, paid, target.fingerprint(cid))}


def under(s):
    return (f"All {s['claims']} claims, this way: {s['wrong_paid']} wrong line{'' if s['wrong_paid'] == 1 else 's'} paid, "
            f"{s['good_stopped']} good line{'' if s['good_stopped'] == 1 else 's'} stopped, "
            f"{s['words']:,} words of rules read for each claim on average.")


def same_note():
    counts = {(s["wrong_paid"], s["good_stopped"]) for s in map(grading.summary, instructions.WAYS)}
    if len(counts) == 1:
        return "All three ways of writing made the same number of mistakes here. Only the words read differ."
    return ""


@app.post("/api/yes")
async def yes(body: Yes, x_visitor: str = Header()):
    store = visitor(x_visitor)
    cid = known(store, body.claim)
    if body.seen and cid not in store.payments and body.seen != store.fingerprint(cid):
        raise HTTPException(409, "The claim changed since you read it. Check it again, then say yes.")
    try:
        store.say_yes(cid, body.manager)
    except Refusal as refusal:
        raise HTTPException(409, str(refusal)) from None
    error, result = await replay.call(store, "pay_claim", {"claim": cid})
    if error:
        raise HTTPException(409, result)
    claim = store.get_claim(cid)
    return {"paid": result, "sheet": sheet.render(claim, store.decisions[cid], store.payable(cid), result, "")}


@app.post("/api/reset")
def reset(x_visitor: str = Header()):
    visitor(x_visitor)
    VISITORS[x_visitor] = Store()
    return {"ok": True}


@app.get("/api/instructions")
def show_instructions(way: Way):
    folder = instructions.skill_dir(way)
    names = ["SKILL.md", *sorted(str(p.relative_to(folder)) for d in ("references", "scripts") for p in (folder / d).glob("*.*"))]
    return {"files": {n: (folder / n).read_text() for n in names}}


@app.get("/api/log")
def log(way: Way, claim: str):
    known(Store(), claim)
    return recorded(way, claim)


@app.get("/plugin.zip")
def plugin_zip():
    buffer = io.BytesIO()
    root = instructions.ROOT / "plugin"
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as z:
        for path in sorted(root.rglob("*")):
            if path.is_file() and "__pycache__" not in path.parts:
                z.write(path, Path("expense-claims") / path.relative_to(root))
    return Response(buffer.getvalue(), media_type="application/zip",
                    headers={"Content-Disposition": 'attachment; filename="expense-claims-plugin.zip"'})


def main():
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "8080")), log_level="warning")
