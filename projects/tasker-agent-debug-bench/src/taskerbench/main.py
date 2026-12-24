"""HTTP layer. It keeps nothing about a visitor: the browser sends the builds and the memos with each request."""
import os
from datetime import date
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import AfterValidator, BaseModel, Field, StringConstraints, model_validator

from . import bench, llm, steps
from .sample import SAMPLE

MAX_BODY = 600_000
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Code = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9][A-Za-z0-9/-]{0,11}$")]
Version = Annotated[str, StringConstraints(pattern=r"^\d{1,4}\.\d{1,4}\.\d{1,6}$")]
CaseId = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9-]{1,12}$")]


def _iso_day(text: str) -> str:
    try:
        day = date.fromisoformat(text)
    except ValueError:
        raise ValueError("not a date") from None
    if not 2000 <= day.year <= 2099:
        raise ValueError("the year must be between 2000 and 2099")
    return day.isoformat()


Day = Annotated[str, AfterValidator(_iso_day)]


class Office(BaseModel):
    code: Code
    names: list[Text] = Field(max_length=10)
    cui: bool


class Build(BaseModel):
    version: Version
    settings: dict[str, str]
    offices: list[Office] = Field(min_length=1, max_length=40)

    @model_validator(mode="after")
    def known(self):
        for spec in steps.SETTINGS:
            if self.settings.get(spec["key"]) not in [o["value"] for o in spec["options"]]:
                raise ValueError(f"unknown value for {spec['key']}")
        if self.settings.keys() - steps.BY_KEY.keys():
            raise ValueError("unknown setting")
        names = [steps.norm(n) for o in self.offices for n in o.names]
        if twice := next((n for n in names if names.count(n) > 1), None):
            raise ValueError(f"\"{twice}\" is in the office table twice")
        codes = [o.code for o in self.offices]
        if len(set(codes)) != len(codes):
            raise ValueError("an office code is in the table twice")
        return self


class Read(BaseModel):
    suspense: Text | None
    lead: Text | None
    coords: list[Text] = Field(max_length=20)
    marking: Literal["CUI", "UNCLASSIFIED"]


class Due(BaseModel):
    due: Day | None


class Route(BaseModel):
    lead: str | None = Field(max_length=12)
    coords: list[Annotated[str, StringConstraints(max_length=12)]] = Field(max_length=20)


class Plan(BaseModel):
    # Counted back from a due date, so it may fall in the year before the earliest one accepted.
    internal: date | None


class Gate(BaseModel):
    decision: Literal["hold", "release"]
    reasons: list[Literal["no_date", "no_office", "no_time", "cui"]] = Field(max_length=4)


class Expected(BaseModel):
    read: Read
    date: Due
    route: Route
    plan: Plan
    gate: Gate


class Memo(BaseModel):
    id: CaseId
    title: Text
    dated: Day
    memo: str = Field(min_length=1, max_length=6000)


class Case(Memo):
    expected: Expected


class RunBody(BaseModel):
    base: Build
    draft: Build
    cases: list[Case] = Field(min_length=1, max_length=30)
    reader: Literal["rules", "model"] = "rules"

    @model_validator(mode="after")
    def one_of_each(self):
        if len({c.id for c in self.cases}) != len(self.cases):
            raise ValueError("two memos have the same number")
        return self


class RepairBody(RunBody):
    case_id: CaseId


class ReleaseBody(RunBody):
    # The newest number already used. After going back to an older build it is ahead of the base.
    latest: Version | None = None


class PreviewBody(BaseModel):
    build: Build
    memo: Memo
    reader: Literal["rules", "model"] = "rules"


class ConfirmBody(BaseModel):
    build: Build
    memo: Memo
    read: Read
    due: Day | None = None
    lead: Code | None = None


class Limit:
    """Refuses a body over the limit while it arrives, before it is held in memory."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        chunks, size, more = [], 0, True
        while more:
            message = await receive()
            if message["type"] == "http.disconnect":
                return None
            chunks.append(message.get("body", b""))
            size += len(chunks[-1])
            more = message.get("more_body", False)
            if size > MAX_BODY:
                return await JSONResponse({"detail": "The request is too large"}, 413)(scope, receive, send)
        body = {"type": "http.request", "body": b"".join(chunks), "more_body": False}
        first = [body]

        async def replay():
            return first.pop() if first else await receive()

        return await self.app(scope, replay, send)


app = FastAPI(title="Tasker agent debug bench")
app.add_middleware(Limit)
Visitor = Annotated[str, Header(alias="x-visitor-id", max_length=64, pattern=r"^[A-Za-z0-9-]*$")]


def _reader(kind: str, visitor: str):
    return llm.LiveReader(visitor) if kind == "model" else bench.rules_reader


def _sources(read, cases: list[dict], build: dict) -> dict | None:
    """Who read each memo: None for the rules throughout, else a reason per memo the model did not read."""
    if not isinstance(read, llm.LiveReader):
        return None
    why = {c["id"]: read.why_rules(c, build["settings"]) for c in cases}
    rules = {k: v for k, v in why.items() if v}
    return {"model": len(why) - len(rules), "rules": len(rules), "why": rules}


def _runs(body: RunBody, visitor: str):
    data = body.model_dump(mode="json")
    read = _reader(body.reader, visitor)
    base, draft, cases = data["base"], data["draft"], data["cases"]
    before = bench.run(base, cases, read)
    after = bench.run(draft, cases, read)
    return data, read, before, after, _sources(read, cases, draft)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/sample")
def sample():
    return {**SAMPLE, "settings": steps.SETTINGS, "steps": [{"id": s, "name": bench.STEP_NAMES[s]} for s in bench.STEPS],
            "reasons": bench.REASONS, "model_connected": llm.configured()}


@app.post("/api/run")
def run(body: RunBody, x_visitor_id: Visitor = ""):
    data, _, before, after, reads = _runs(body, x_visitor_id)
    cmp = bench.compare(before, after)
    return {"base": before, "draft": after, "compare": cmp, "changes": bench.changes(data["base"], data["draft"]),
            "gate": bench.gate(data["base"], data["draft"], cmp, reads), "reads": reads,
            "prompt": llm.prompt(data["draft"]["settings"])}


@app.post("/api/repairs")
def repairs(body: RepairBody, x_visitor_id: Visitor = ""):
    data = body.model_dump(mode="json")
    if body.case_id not in {c.id for c in body.cases}:
        raise HTTPException(404, "That memo is not in the test set")
    read = _reader(body.reader, x_visitor_id)
    return bench.repairs(data["base"], data["draft"], data["cases"], body.case_id, read)


@app.post("/api/release")
def release(body: ReleaseBody, x_visitor_id: Visitor = ""):
    data, _, before, after, reads = _runs(body, x_visitor_id)
    try:
        return bench.release(data["base"], data["draft"], data["cases"], before, after, reads,
                             body.latest)
    except bench.Blocked as e:
        raise HTTPException(409, f"Not released. {e}") from None


@app.post("/api/preview")
def preview(body: PreviewBody, x_visitor_id: Visitor = ""):
    data = body.model_dump(mode="json")
    read = _reader(body.reader, x_visitor_id)
    said = bench.chain(data["memo"], data["build"], read)
    return {"steps": said, "reads": _sources(read, [data["memo"]], data["build"])}


@app.post("/api/confirm")
def confirm(body: ConfirmBody):
    """Turns a visitor's memo and the answers they confirmed into a test memo."""
    data = body.model_dump(mode="json")
    for label, value in [("suspense", body.read.suspense), ("lead office", body.read.lead),
                         *(("coordinating office", c) for c in body.read.coords)]:
        if value and not llm.in_memo(value, body.memo.memo):
            raise HTTPException(422, f"The {label} \"{value}\" is not in the memo. Copy the words as the memo has them.")
    if body.lead and body.lead not in {o.code for o in body.build.offices}:
        raise HTTPException(422, f"{body.lead} is not in the office table")
    return bench.complete(data["build"], data["memo"], {"read": data["read"], "due": body.due, "lead": body.lead})


_dist = Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web" / "dist"))
if _dist.is_dir():
    app.mount("/", StaticFiles(directory=_dist, html=True))
