import re
from contextlib import contextmanager
from pathlib import Path
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from . import check, model, plan, reader, run, sample
from .catalogue import DEPOTS, ITEMS, TODAY, units
from .replay import advise
from .stock import free
from .store import Gone, Store
from .words import day
from .world import Booking, Fault, Limits, World, busy
from .world import Request as ChangeRequest

MAX_BODY = 3_000_000  # a browser hands back a whole copy, with every plan and run in it
MAX_REQUESTS = 40
app = FastAPI(title="Show order change agent")
store = Store()


@app.middleware("http")
async def small_bodies_only(request: Request, call_next):
    size = 0
    parts = []
    async for part in request.stream():
        size += len(part)
        if size > MAX_BODY:
            return JSONResponse({"detail": "That is too much text for one request"}, 413)
        parts.append(part)
    request._body = b"".join(parts)
    return await call_next(request)


@app.exception_handler(Gone)
async def gone(_, __):
    return JSONResponse({"detail": "This server has no copy of your work. Open it again."}, 410)


WORDS = {
    "sender": "Give the address of the sender, like name@example.com",
    "text": "Paste the email first. It can have up to 3,000 characters",
    "subject": "The subject can have up to 120 characters",
    "qty": "The number has to be a whole number from 1 to 100,000",
} | {k: "Each limit has to be a whole number, 0 or more. A margin goes up to 100% and days up to 60"
     for k in Limits.model_fields}


@app.exception_handler(RequestValidationError)
async def said_plainly(_, exc: RequestValidationError):
    fields = [str(e["loc"][-1]) for e in exc.errors()]
    said = dict.fromkeys(WORDS.get(f, f"The server cannot use “{f[:40]}”") for f in fields)
    return JSONResponse({"detail": ". ".join(said)}, 422)


def visitor(x_workspace: Annotated[str, Header()] = "") -> str:
    if not re.fullmatch(r"[a-zA-Z0-9-]{8,40}", x_workspace):
        raise HTTPException(422, "The x-workspace header is missing")
    return x_workspace


Visitor = Annotated[str, Depends(visitor)]


@contextmanager
def opened(who: str):
    with store.lock(who):
        world = store.load(who)
        yield world, lambda: store.save(who, world)


def pick(world: World, rid: str) -> ChangeRequest:
    req = world.request(rid)
    if not req:
        raise HTTPException(404, "There is no such request")
    return req


def meaning(req: ChangeRequest) -> tuple:
    r = req.reading
    return ([c.model_dump(exclude={"quote", "note"}) for c in r.changes], r.unread)


def replan(world: World) -> None:
    for r in world.requests:
        if r.status == "open":
            r.plan = plan.make(world, r)


def fresh() -> World:
    world = sample.seed()
    for r in world.requests:
        order = world.orders[r.order]
        r.reading = check.finish(reader.read(r.text, order), r.text, order)
        r.reading.why_rules = "" if model.configured() else "No language model is connected"
    replan(world)
    return world


def answer(world: World, **more) -> dict:
    return {"world": world.model_dump(mode="json"), "model": model.configured(), **more}


class Open(BaseModel):
    snapshot: dict | None = None


class Paste(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    order: str
    sender: str = Field(min_length=3, max_length=200, pattern=r"^\S+@\S+$")
    subject: str = Field(default="", max_length=120)
    text: str = Field(min_length=3, max_length=3000)


class Answer(BaseModel):
    change: int = Field(ge=0)
    item: str | None = None
    qty: int | None = Field(default=None, ge=1, le=100_000)


class Approve(BaseModel):
    fingerprint: str


class Rival(BaseModel):
    item: str
    depot: str
    qty: int = Field(ge=1, le=100_000)


class FaultIn(BaseModel):
    fault: Fault


class ReadIn(BaseModel):
    by: Literal["model", "rules"] = "model"


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "model": model.configured()}


@app.get("/api/catalogue")
def catalogue() -> dict:
    items = {c: {"name": i.name, "many": units(2, c)[2:], "rate": i.rate, "partner_rate": i.partner_rate}
             for c, i in ITEMS.items()}
    return {"items": items, "depots": DEPOTS, "today": f"{day(TODAY)} {TODAY.year}", "limits": Limits().model_dump()}


@app.post("/api/open")
def open_workspace(body: Open, who: Visitor) -> dict:
    """Finds the visitor's copy. If the server slept, the browser hands back the copy it kept."""
    with store.lock(who):
        try:
            return answer(store.load(who), restored=False)
        except Gone:
            pass
        world, restored = None, False
        if body.snapshot:
            try:
                world = World.model_validate(body.snapshot)
                replan(world)
                restored = True
            except (ValueError, KeyError, TypeError, OverflowError):
                world = None
        world = world if restored else fresh()
        store.save(who, world)
        return answer(world, restored=restored)


@app.post("/api/reset")
def reset(who: Visitor) -> dict:
    with store.lock(who):
        world = fresh()
        store.save(who, world)
        return answer(world)


@app.post("/api/requests", status_code=201)
def paste(body: Paste, who: Visitor) -> dict:
    with opened(who) as (world, save):
        if body.order not in world.orders:
            raise HTTPException(422, "There is no such order")
        twin = next((r for r in world.requests if r.order == body.order and check.flat(r.text)
                     == check.flat(body.text)), None)
        if twin:
            raise HTTPException(409, f"The same email is already in the list as “{twin.subject}”. "
                                     "It is not worked twice")
        if len(world.requests) >= MAX_REQUESTS:
            raise HTTPException(409, "The list is full. Reset the sample data first")
        world.counter += 1
        order = world.orders[body.order]
        req = ChangeRequest(id=f"P{world.counter}", order=body.order, sender=body.sender, own=True, text=body.text,
                            subject=body.subject.strip() or "Your own email")
        req.reading = check.finish(reader.read(req.text, order), req.text, order)
        req.reading.why_rules = "" if model.configured() else "No language model is connected"
        req.plan = plan.make(world, req)
        world.requests.insert(0, req)
        save()
        return answer(world, id=req.id)


@app.post("/api/requests/{rid}/read")
def read(rid: str, body: ReadIn, who: Visitor) -> dict:
    with opened(who) as (world, _):
        req = pick(world, rid)
        if req.status != "open":
            raise HTTPException(409, "This request is already being handled")
        order = world.orders[req.order]
    # The model may take many seconds, so nobody waits for the lock meanwhile.
    if body.by == "model":
        reading = model.read(req.text, order, who)
    else:
        reading = check.finish(reader.read(req.text, order), req.text, order)
    with opened(who) as (world, save):
        req = pick(world, rid)
        if req.status != "open" or world.orders[req.order] != order:
            raise HTTPException(409, "The order changed while the email was being read. Read it again")
        old, before = req.plan, meaning(req)
        req.reading = reading
        if meaning(req) != before:  # the same reading leaves the plan a person may be looking at alone
            req.plan = plan.make(world, req)
            req.plan["changed"] = plan.differences(old, req.plan)
        save()
        return answer(world)


@app.post("/api/requests/{rid}/plan")
def plan_again(rid: str, who: Visitor) -> dict:
    with opened(who) as (world, save):
        req = pick(world, rid)
        if req.status == "open":
            old = req.plan
            req.plan = plan.make(world, req)
            if old.get("fingerprint") != req.plan["fingerprint"]:
                req.plan["changed"] = plan.differences(old, req.plan)
            save()
        return answer(world)


def act(who: str, rid: str, action) -> JSONResponse:
    """Runs one action. The answer always carries the new state, also when the action was stopped."""
    with opened(who) as (world, save):
        req = pick(world, rid)
        try:
            action(world, req, save)
        except run.Conflict as e:
            return JSONResponse(answer(world, detail=str(e)), 409)
        if req.run and req.run.state == "stopped":
            return JSONResponse(answer(world, detail=req.run.message), 424)
        if req.status == "open" and req.past_runs:
            return JSONResponse(answer(world, detail=req.past_runs[-1].message), 409)
        return JSONResponse(answer(world))


@app.post("/api/requests/{rid}/approve")
def approve(rid: str, body: Approve, who: Visitor) -> JSONResponse:
    def go(world, req, save):
        by = "The agent, within its limits" if req.plan.get("verdict") == "alone" else "Rep lead"
        run.approve(world, req, body.fingerprint, by, save)
    return act(who, rid, go)


@app.post("/api/work")
def work(who: Visitor) -> dict:
    """The agent goes through the inbox: does what its limits allow, asks what it must ask, leaves the rest."""
    done, asked, stopped = [], [], []
    with opened(who) as (world, save):
        for req in world.requests:
            if req.status != "open":
                continue
            req.plan = plan.make(world, req)
            try:
                if req.plan["verdict"] == "alone":
                    run.approve(world, req, req.plan["fingerprint"], "The agent, within its limits", save)
                    (done if req.status == "done" else stopped).append(req.id)
                elif req.plan["verdict"] == "ask":
                    run.ask(world, req, save)
                    asked.append(req.id)
            except run.Conflict:
                continue
        save()
        waiting = sum(r.status == "open" for r in world.requests)
        return answer(world, done=done, asked=asked, stopped=stopped, waiting=waiting)


@app.post("/api/requests/{rid}/recover")
def recover(rid: str, who: Visitor) -> JSONResponse:
    return act(who, rid, run.recover)


@app.post("/api/requests/{rid}/ask")
def ask(rid: str, who: Visitor) -> dict:
    with opened(who) as (world, save):
        try:
            run.ask(world, pick(world, rid), save)
        except run.Conflict as e:
            raise HTTPException(409, str(e)) from e
        return answer(world)


@app.post("/api/requests/{rid}/answer")
def customer_answer(rid: str, body: Answer, who: Visitor) -> dict:
    with opened(who) as (world, save):
        req = pick(world, rid)
        q = next((q for q in req.plan.get("questions", []) if q["change"] == body.change), None)
        if req.status != "waiting" or not q:
            raise HTTPException(409, "No question is open for this request")
        c = req.reading.changes[body.change]
        if q["kind"] == "item":
            if body.item not in q["options"]:
                raise HTTPException(422, "Pick one of the items in the question")
            c.item = body.item
            c.note = f"The customer answered: {ITEMS[body.item].name}"
        else:
            if not body.qty:
                raise HTTPException(422, "Give a whole number from 1 to 100,000")
            c.qty, c.all = body.qty, False
            c.note = f"The customer answered: {body.qty}"
        req.plan = plan.make(world, req)
        req.status = "waiting" if req.plan["questions"] else "open"
        save()
        return answer(world)


@app.post("/api/requests/{rid}/hand-over")
def hand_over(rid: str, who: Visitor) -> dict:
    with opened(who) as (world, save):
        try:
            run.hand_over(world, pick(world, rid), save)
        except run.Conflict as e:
            raise HTTPException(409, str(e)) from e
        return answer(world)


@app.post("/api/requests/{rid}/rival")
def rival(rid: str, body: Rival, who: Visitor) -> dict:
    """Another rep books gear for the same days. The plan on the screen is left as it was."""
    with opened(who) as (world, save):
        order = world.orders[pick(world, rid).order]
        if body.item not in ITEMS or body.depot not in DEPOTS:
            raise HTTPException(422, "There is no such item or depot")
        start, end = busy(order.depot, body.depot, order.prep, order.ret)
        left = free(world, body.item, body.depot, start, end)
        if body.qty > left:
            raise HTTPException(422, f"Only {units(left, body.item)} free in {DEPOTS[body.depot]} on those days")
        if len(world.bookings) >= 1000:
            raise HTTPException(409, "Too many bookings. Reset the sample data first")
        world.counter += 1
        world.bookings.append(Booking(who=f"Other show {world.counter}", item=body.item, depot=body.depot,
                                      qty=body.qty, start=start, end=end))
        save()
        return answer(world, detail=f"Another rep has booked {units(body.qty, body.item)} in {DEPOTS[body.depot]}. "
                                    "Your plan was made before that")


@app.put("/api/fault")
def fault(body: FaultIn, who: Visitor) -> dict:
    with opened(who) as (world, save):
        world.fault = body.fault
        save()
        return answer(world)


@app.post("/api/replay")
def replay(body: Limits) -> dict:
    return advise(body)


@app.put("/api/limits")
def limits(body: Limits, who: Visitor) -> dict:
    with opened(who) as (world, save):
        world.limits = body
        replan(world)
        save()
        return answer(world)


app.mount("/", StaticFiles(directory=Path(__file__).parent / "static", html=True), name="static")
