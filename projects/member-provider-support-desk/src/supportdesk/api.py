from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import ai, rules

app = FastAPI(title="Member and provider support desk")
DESKS: OrderedDict[str, dict] = OrderedDict()
PAGE = Path(__file__).parent / "static" / "index.html"


class Identity(BaseModel):
    first: str = Field(max_length=40)
    second: str = Field(max_length=40)


class Action(BaseModel):
    values: dict[str, str]


class DraftAsk(BaseModel):
    kind: str = Field(pattern="^(note|message|escalation)$")


class Sign(BaseModel):
    text: str = Field(min_length=1, max_length=1500)
    judgement: str = Field(default="", max_length=300)


def desk_for(visitor: str) -> dict:
    if visitor not in DESKS:
        DESKS[visitor] = rules.new_desk()
        while len(DESKS) > 200:
            DESKS.popitem(last=False)
    DESKS.move_to_end(visitor)
    return DESKS[visitor]


def run(fn, *args):
    try:
        return fn(*args)
    except rules.Refused as e:
        raise HTTPException(409, str(e)) from None


Visitor = Header("anon", alias="x-visitor-id", max_length=64)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def page():
    return FileResponse(PAGE)


@app.get("/api/queue")
def queue(visitor: str = Visitor):
    return [{k: c[k] for k in ("id", "channel", "who", "subject", "status", "kind")}
            for c in desk_for(visitor)["contacts"].values()]


@app.post("/api/reset")
def reset(visitor: str = Visitor):
    DESKS.pop(visitor, None)
    return {"ok": True}


@app.get("/api/contacts/{cid}")
def show(cid: str, visitor: str = Visitor):
    return run(rules.view, desk_for(visitor), cid)


@app.post("/api/contacts/{cid}/verify")
def verify(cid: str, body: Identity, visitor: str = Visitor):
    desk = desk_for(visitor)
    run(rules.verify, desk, cid, body.first, body.second)
    return rules.view(desk, cid)


@app.post("/api/contacts/{cid}/act")
def act(cid: str, body: Action, visitor: str = Visitor):
    desk = desk_for(visitor)
    run(rules.act, desk, cid, body.values)
    return rules.view(desk, cid)


@app.post("/api/contacts/{cid}/draft")
def make_draft(cid: str, body: DraftAsk, visitor: str = Visitor):
    desk = desk_for(visitor)
    c = run(rules.contact, desk, cid)
    if not c["outcome"]:
        raise HTTPException(409, "Record an outcome first")
    name = desk["members"][c["member"]]["name"]
    facts = (f"Reference: {c['ref']}\nChannel: {c['channel']}\nMember: {name}\nReason: {c['subject']}\n"
             f"Done: {c['outcome']}\nNext: {c['next']}")
    if body.kind == "message":
        to = "there" if c["who"] == "provider" else name.split()[0]
        fallback = (f"Hi {to},\n\n{c['outcome']}. Next step: {c['next']}. Your reference is {c['ref']}.\n\n"
                    "Thank you for reaching out.")
        required = [c["ref"]]
    else:
        fallback = f"Reason: {c['subject']}\nDone: {c['outcome']}\nNext: {c['next']}"
        required = ["Reason:", "Done:", "Next:"]
    c["draft"] = ai.draft(body.kind, facts, required, fallback, visitor)
    return rules.view(desk, cid)


@app.post("/api/contacts/{cid}/sign")
def sign(cid: str, body: Sign, visitor: str = Visitor):
    desk = desk_for(visitor)
    c = run(rules.contact, desk, cid)
    if not c["draft"]:
        raise HTTPException(409, "Draft a record first")
    if c["signed"]:
        raise HTTPException(409, "Already signed")
    edited = body.text.strip() != c["draft"]["text"].strip()
    if not edited and not body.judgement.strip():
        raise HTTPException(409, "Edit the draft, or write what you checked before signing")
    c["signed"] = {"text": body.text.strip(), "source": c["draft"]["source"], "edited": edited,
                   "judgement": body.judgement.strip()}
    desk["members"][c["member"]]["notes"].append(f"{c['ref']} ({c['draft']['kind']}): {body.text.strip()}")
    return rules.view(desk, cid)


@app.post("/api/handoff")
def handoff(visitor: str = Visitor):
    contacts = sorted(desk_for(visitor)["contacts"].values(), key=lambda c: c["status"] == "Done")
    lines = [f"{c['id']} {c['status']}: {c['subject']}. " + (f"Next: {c['next']}" if c["outcome"] else "Not started")
             for c in contacts]
    return ai.draft("handoff", "\n".join(lines), [c["id"] for c in contacts], "\n".join(lines), visitor)
