import asyncio
import os
from contextlib import asynccontextmanager
from pathlib import Path
from threading import Lock, Thread
from typing import Annotated, Literal

import numpy as np
import pandas as pd
from fastapi import FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import features, intake, note, plant, release
from .judge import Policy, SiteSetting, judge

WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist" / "web" / "browser"))
MAX_BODY = 4_000_000
# The server is small: a few full-size files at the same moment would use up its memory and stop it for everybody.
BIG_BODY = 200_000
WAIT_FOR_SLOT = 40
UPLOAD_SECONDS = 60
_own_file = Lock()
Money = Annotated[float, Field(ge=0, le=1_000_000, allow_inf_nan=False)]
Level = Annotated[float, Field(ge=0.01, le=0.99, allow_inf_nan=False)]
Split = Literal["wafers", "lots"]
Build = Literal["rc1", "rc2", "rc3"]


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Trains while the first visitor reads; /health does not wait for it.
    Thread(target=release.scored, args=("wafers", "rc1"), daemon=True).start()
    yield


app = FastAPI(title="Fault model site sign-off", lifespan=lifespan)


class BodyLimit:
    """Reads the body before the app does, and stops at the limit whatever length the sender declared.

    At most three big bodies are held at a time. The next one waits for a place, and is told so if none comes free.
    """

    slots = asyncio.Semaphore(3)

    def __init__(self, inner):
        self.inner = inner

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] != "POST":
            return await self.inner(scope, receive, send)
        held = None
        try:
            parts, size, more, until = [], 0, True, None
            while more:
                left = None if until is None else max(0, until - asyncio.get_running_loop().time())
                try:
                    message = await asyncio.wait_for(receive(), left)
                except TimeoutError:
                    return await _refuse(408, "The file took too long to arrive. Try again.", scope, receive, send)
                if message["type"] == "http.disconnect":
                    return None
                parts.append(message.get("body", b""))
                size += len(parts[-1])
                more = message.get("more_body", False)
                if size > MAX_BODY:
                    text = "The file is larger than 4 MB. Send fewer weeks or fewer sites."
                    return await _refuse(413, text, scope, receive, send)
                if size > BIG_BODY and held is None:
                    try:
                        await asyncio.wait_for(self.slots.acquire(), WAIT_FOR_SLOT)
                    except TimeoutError:
                        text = "Other files are being judged right now. Try again in a minute."
                        return await _refuse(503, text, scope, receive, send)
                    held = self.slots
                    until = asyncio.get_running_loop().time() + UPLOAD_SECONDS
            body = [{"type": "http.request", "body": b"".join(parts), "more_body": False}]
            parts.clear()
            return await self.inner(scope, lambda: _next(body, receive), send)
        finally:
            if held is not None:
                held.release()


async def _refuse(status: int, text: str, scope, receive, send) -> None:
    await JSONResponse({"detail": text}, status)(scope, receive, send)


async def _next(body: list, receive):
    return body.pop() if body else await receive()


app.add_middleware(BodyLimit)


class Setting(BaseModel):
    level: Level
    false_stop_cost: Money
    missed_wafer_cost: Money


class Rules(BaseModel):
    max_disagree_pct: float = Field(0.5, ge=0, le=100, allow_inf_nan=False)
    min_fault_lots: int = Field(6, ge=1, le=1000)
    min_good_per_chamber: int = Field(50, ge=1, le=100_000)
    max_false_per_100: float = Field(3.0, ge=0, le=100, allow_inf_nan=False)


class Question(BaseModel):
    csv: str | None = None  # the team's own wafers; without it, the sample
    split: Split = "wafers"
    build: Build = "rc1"
    release_level: Level = release.RELEASE_LEVEL
    settings: dict[str, Setting] = Field(default_factory=dict, max_length=50)
    rules: Rules = Rules()


class NoteQuestion(Question):
    site: str = Field(max_length=60)


class Trace(BaseModel):
    chamber: str = Field(max_length=60)
    split: Split = "wafers"
    build: Build = "rc1"
    values: list[list[Annotated[float, Field(ge=-1e5, le=1e5, allow_inf_nan=False)] | None]]


@app.exception_handler(RequestValidationError)
async def unreadable(_, error: RequestValidationError) -> JSONResponse:
    first = error.errors()[0]
    where = " ".join(str(x).replace("_", " ") for x in first["loc"] if x != "body")
    return JSONResponse({"detail": f"{where or 'The request'}: {first['msg'].lower()}."}, 422)


def answer(q: Question) -> dict:
    if q.csv is None:
        return work_out(q)
    with _own_file:
        return work_out(q)


def work_out(q: Question) -> dict:
    if q.csv is not None:
        try:
            rows = intake.read(q.csv)
        except intake.BadFile as e:
            raise HTTPException(422, str(e)) from e
        settings, level = {}, q.release_level
        about = {}
    else:
        rows, level = release.scored(q.split, q.build), release.RELEASE_LEVEL
        settings = {s.name: SiteSetting(level, s.false_stop_cost, s.missed_wafer_cost) for s in plant.SITES}
        about = {s.name: {"makes": s.makes, "link": s.link, "in_notebook": s.in_notebook} for s in plant.SITES}
    settings |= {name: SiteSetting(**s.model_dump()) for name, s in q.settings.items()}
    out = judge(rows, settings, Policy(**q.rules.model_dump()), level)
    for s in out["sites"]:
        s["about"] = about.get(s["site"])
    out["release_level"] = level
    out["sample"] = None if q.csv is not None else {
        "split": q.split, "build": q.build, "test": release.train(q.split)[2],
        "claim": release.train("wafers")[2]}
    return out


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/api/judge")
def judged(q: Question) -> dict:
    return answer(q)


@app.post("/api/note")
def field_note(q: NoteQuestion) -> dict:
    sites = answer(q)["sites"]
    site = next((s for s in sites if s["site"] == q.site), None)
    if not site:
        raise HTTPException(404, "No such site in these wafers.")
    return note.write(site, [s["site"] for s in sites], q.rules.max_false_per_100)


@app.get("/api/sample-file")
def sample_file(split: Split = "lots", build: Build = "rc1") -> Response:
    return Response(intake.write(release.scored(split, build)), media_type="text/csv", headers={
        "Cache-Control": "private, no-store", "Content-Disposition": 'attachment; filename="scored-wafers.csv"'})


def both_ways(traces: np.ndarray, chamber: str, split: str, build: str) -> dict:
    model, _, _ = release.train(split)
    baseline = release.plant_data()[3]
    ours, theirs = features.notebook(traces), features.product(traces, build)
    score = [float(model.predict_proba(release.relative(x, pd.Series([chamber]), baseline).reshape(1, -1))[0, 1])
             for x in (ours, theirs)]
    return {"notebook_score": round(score[0], 2), "product_score": round(score[1], 2),
            "features": [{"sensor": s[0], "unit": s[1], "names": features.FEATURES,
                          "notebook": ours[0, i].round(2).tolist(), "product": theirs[0, i].astype(float).round(2).tolist()}
                         for i, s in enumerate(plant.SENSORS)]}


@app.get("/api/wafer/{run}")
def wafer(run: str, split: Split = "wafers", build: Build = "rc1") -> dict:
    runs, traces, _, _ = release.plant_data()
    found = runs.index[runs["run"] == run]
    if not len(found):
        raise HTTPException(404, "No such wafer in the sample.")
    row, trace = runs.loc[found[0]], traces[found[0]]
    return {"run": run, "chamber": row["chamber"], "site": row["site"], "fault": bool(row["fault"]),
            "values": [[None if np.isnan(v) else float(v) for v in sensor] for sensor in trace],
            **both_ways(trace[None], row["chamber"], split, build)}


@app.post("/api/trace")
def trace_scored(q: Trace) -> dict:
    if q.chamber not in release.plant_data()[3]:
        raise HTTPException(404, "No such chamber in the sample.")
    if len(q.values) != len(plant.SENSORS) or any(len(v) != plant.SAMPLES for v in q.values):
        raise HTTPException(422, f"Each of the {len(plant.SENSORS)} sensors needs {plant.SAMPLES} places. "
                                 "Leave a place empty for a missing sample.")
    for sensor, v in zip(plant.SENSORS, q.values):
        for part, name in ((v[:features.THIRD], "first"), (v[-features.THIRD:], "last")):
            if all(x is None for x in part):
                raise HTTPException(422, f"{sensor[0]}: the {name} {features.THIRD} samples are all missing, "
                                         "so no drift can be worked out.")
    return both_ways(np.array([q.values], dtype=float), q.chamber, q.split, q.build)


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
