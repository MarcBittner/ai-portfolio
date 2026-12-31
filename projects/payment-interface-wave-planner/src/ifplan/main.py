import json
from pathlib import Path

from anyio import CapacityLimiter, to_thread
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles

from .data import sample
from .plan import BadInput, levers, read_csv, schedule, to_csv
from .review import bid, design, standards

MAX_BYTES = 200_000
LIMITS = {"engineers": (1, 60, 9), "weeks": (4, 156, 44), "freeze": (0, 26, 6), "seats": (1, 40, 4), "review_weeks": (1, 12, 2)}
SLOTS = CapacityLimiter(2)
STATIC = Path(__file__).parent / "static"

app = FastAPI(title="Interface deadline planner", docs_url=None, redoc_url=None, openapi_url=None)


def work(body: dict) -> dict:
    settings = {}
    for name, (low, high, default) in LIMITS.items():
        value = body.get(name, default)
        if type(value) is not int or not low <= value <= high:
            raise BadInput(f"{name}: a whole number from {low} to {high}.")
        settings[name] = value
    if settings["freeze"] >= settings["weeks"]:
        raise BadInput("freeze: shorter than the weeks left.")
    settings |= {name: body.get(name) is True for name in ("edge", "defer")}
    text = body.get("csv")
    if text is not None and not isinstance(text, str):
        raise BadInput("csv: text.")
    rows = read_csv(text) if text else sample()
    plan = schedule(rows, **settings)
    return {"settings": settings, "plan": plan, "levers": levers(rows, settings, plan), "interfaces": [{**r, "design": design(r)} for r in rows],
            "standards": standards(rows), "bid": bid(rows, settings, plan)}


@app.post("/api/plan")
async def post_plan(request: Request) -> dict:
    raw = bytearray()
    async for part in request.stream():
        raw += part
        if len(raw) > MAX_BYTES:
            raise HTTPException(413, "The file is over 200 kB.")
    try:
        body = json.loads(raw or b"{}")
    except (ValueError, RecursionError):
        raise HTTPException(422, "The request is not valid JSON.") from None
    if not isinstance(body, dict):
        raise HTTPException(422, "Send a JSON object.")
    try:
        return await to_thread.run_sync(work, body, limiter=SLOTS)
    except BadInput as e:
        raise HTTPException(422, str(e)) from None


@app.get("/api/sample.csv")
def sample_csv() -> Response:
    return Response(to_csv(sample()), media_type="text/csv", headers={"Content-Disposition": 'attachment; filename="interfaces.csv"', "Cache-Control": "no-store"})


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html", headers={"Cache-Control": "no-cache"})


app.mount("/static", StaticFiles(directory=STATIC), name="static")
