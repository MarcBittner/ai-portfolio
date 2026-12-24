from __future__ import annotations

import json
import threading
import time
from collections import Counter
from contextlib import asynccontextmanager
from dataclasses import dataclass, replace
from functools import lru_cache
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from . import advise, after, drain
from .intake import BadInput, Dump, History, history, read_dump, read_log
from .samples import SAMPLES, build
from .sim import Levers, Pool

STATIC = Path(__file__).parent / "static"
MAX_BODY = 14_000_000
MAX_RATE = 60.0
# One analysis at a time keeps the memory of two large uploads from adding up.
work = threading.Lock()


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Settings(Strict):
    gpus: int | None = Field(None, ge=0, le=2000)
    sync_rate: float | None = Field(None, ge=0, le=MAX_RATE)
    attempts: int | None = Field(None, ge=1, le=10)
    timeout_s: float | None = Field(None, ge=1, le=600)
    spare_gpus: int | None = Field(None, ge=0, le=500)
    ready_s: float = Field(300, ge=0, le=1800)
    slo: float = Field(99.5, ge=50, le=99.99)


class Step(Strict):
    do: Literal["run", "kill", "undo"]
    after: int = Field(1, ge=1, le=100_000)


class AlertSettings(Strict):
    depth_over: int = Field(200, ge=0, le=1_000_000)
    share_under: float = Field(0.6, gt=0, lt=1)
    for_min: int = Field(3, ge=1, le=30)


class LeverInput(Strict):
    park: Literal["no", "once", "every"] = "no"
    retry_cap_pct: float | None = Field(None, ge=0, le=100)
    refuse_pct: float = Field(0, ge=0, le=100)
    add_gpus: int = Field(0, ge=0, le=500)


class CaseRequest(Strict):
    incident: str | None = None
    dump: str | None = None
    log: str | None = None
    settings: Settings = Settings()
    steps: list[Step] = Field(default_factory=list, max_length=8)
    alerts: AlertSettings = AlertSettings()
    levers: LeverInput = LeverInput()


@dataclass
class Case:
    title: str
    page: str
    dump: Dump
    past: History
    spare_gpus: int = 0


@lru_cache(maxsize=len(SAMPLES))
def sample_case(id_: str) -> Case:
    s = SAMPLES[id_]
    dump_text, log_text = build(s)
    return replace(load(s.title, s.page, dump_text, log_text), spare_gpus=s.spare_gpus)


def load(title: str, page: str, dump_text: str, log_text: str) -> Case:
    dump = read_dump(dump_text)
    return Case(title, page, dump, history(read_log(log_text), len(dump.messages)))


def case_for(r: CaseRequest) -> Case:
    if r.dump is not None or r.log is not None:
        if not (r.dump and r.dump.strip() and r.log and r.log.strip()):
            raise BadInput("Both files are needed: the queue dump says who waits, the job log says how fast jobs run.")
        return load("Your queue", "Read from the two files you gave. They are not stored.", r.dump, r.log)
    if r.incident not in SAMPLES:
        raise BadInput("Choose one of the sample incidents or give a queue dump and a job log.")
    return sample_case(r.incident)


def pool_for(case: Case, s: Settings) -> Pool:
    p = case.past.pool
    streams = p.streams
    if s.sync_rate is not None:
        sync = [x for x in streams if x.reply == "sync"]
        if not sync and s.sync_rate > 0:
            raise BadInput("This log has no callers on the line, so their rate cannot be changed.")
        total = sum(x.rate for x in sync)
        streams = [
            replace(x, rate=s.sync_rate * (x.rate / total if total else 1 / len(sync))) if x.reply == "sync" else x
            for x in streams
        ]
    if sum(x.rate for x in streams) > MAX_RATE:
        raise BadInput(f"More than {MAX_RATE:.0f} new jobs a second is too much for the model on this page.")
    return Pool(
        streams=streams,
        gpus=p.gpus if s.gpus is None else s.gpus,
        timeout_s=s.timeout_s or p.timeout_s,
        attempts=s.attempts or p.attempts,
        backoff_s=p.backoff_s,
        webhook_timeout_s=p.webhook_timeout_s,
    )


def spare_for(case: Case, s: Settings) -> int:
    return case.spare_gpus if s.spare_gpus is None else s.spare_gpus


def _duration(seconds: float) -> str:
    return f"{seconds:.0f} s" if seconds < 120 else f"{seconds / 60:.0f} min"


GROUPS = {
    "dead": "Nobody: the caller has hung up, or will before a GPU could finish",
    "copy": "Nobody: a second copy of a job that is still live",
    "sync": "A caller on the line",
    "webhook": "A webhook: the gateway does not retry it",
    "unknown": "Cannot tell, so it is kept",
}


def view(case: Case, s: Settings) -> dict:
    pool, past, messages = pool_for(case, s), case.past, case.dump.messages
    typical = pool.typical()
    groups = {g: {"id": g, "label": label, "jobs": 0, "gpu_min": 0.0} for g, label in GROUPS.items()}
    for m, reason in zip(messages, drain.classify(messages, past.now, typical, pool.timeouts()), strict=True):
        if reason:
            g = "copy" if reason == "copy" else "dead"
        elif drain.deadline_of(m, pool.timeouts()) is None or m.reply not in ("sync", "webhook"):
            g = "unknown"
        else:
            g = m.reply
        groups[g]["jobs"] += 1
        groups[g]["gpu_min"] += (typical.get(m.model) or 1.0) / 60
    v = advise.verdict(pool, advise.queue_gpu_seconds(pool, messages))
    last = past.minutes[-5:]
    useful, late = sum(r["useful"] for r in last), sum(r["late"] for r in last)
    wait = _duration(v.wait_s) if v.wait_s is not None else "forever"
    if not messages:
        headline, explain = "The queue is empty.", "There is nothing to recover."
    elif v.kind == "feeds_itself":
        headline = "Waiting will not clear this queue. It feeds itself."
        explain = (
            f"First attempts need {v.fresh_gpus:.0f} of your {pool.gpus} GPUs, so there is room. But a job now waits "
            f"{wait} and callers hang up after {pool.timeout_s:.0f} s. Each caller sends up to {pool.attempts} "
            f"attempts, which asks for {v.retry_gpus:.0f} GPUs."
        )
    elif v.kind == "shortage":
        headline = "This is a real shortage. There are more callers than GPUs."
        explain = (
            f"First attempts alone need {v.fresh_gpus:.0f} GPUs and you have {pool.gpus}. "
            "Clearing the queue helps, but somebody has to be refused until there are more GPUs."
        )
    else:
        headline = f"This queue clears by itself in about {_duration(v.eta_s or 0)}."
        if not any(x.reply == "sync" for x in pool.streams):
            who = "Every job here answers to a webhook, so no caller is hanging up."
        elif (v.wait_s or 0) >= pool.timeout_s:
            who = "Callers do time out, but their retries still fit."
        else:
            who = "That is shorter than callers wait, so nobody is timing out."
        explain = (
            f"The work coming in needs {v.fresh_gpus:.0f} of your {pool.gpus} GPUs, and a new job waits {wait}. {who}"
        )
    by_reply = Counter(x.reply for x in pool.streams)
    return {
        "title": case.title,
        "page": case.page,
        "now": after.clock(past.now),
        "kind": v.kind if messages else "empty",
        "headline": headline,
        "explain": explain,
        "depth": len(messages),
        "wait_s": v.wait_s,
        "gpus": pool.gpus,
        "fresh_gpus": round(v.fresh_gpus, 1),
        "retry_gpus": round(v.retry_gpus, 1),
        "useful_share": round(useful / (useful + late), 3) if useful + late else None,
        "groups": [{**g, "gpu_min": round(g["gpu_min"], 1)} for g in groups.values()],
        "copies": groups["copy"]["jobs"],
        "minutes": [{**r, "at": after.clock(r["t"])} for r in past.minutes],
        "timeline": after.timeline(past.minutes),
        "has_sync": by_reply["sync"] > 0,
        "has_webhook": by_reply["webhook"] > 0,
        "settings": {
            "gpus": pool.gpus,
            "sync_rate": round(sum(x.rate for x in pool.streams if x.reply == "sync"), 2),
            "attempts": pool.attempts,
            "timeout_s": pool.timeout_s,
            "spare_gpus": spare_for(case, s),
            "ready_s": s.ready_s,
            "slo": s.slo,
        },
        "models": [
            {"model": x.model, "reply": x.reply, "rate": round(x.rate, 3), "gpu_s": round(x.gpu_s, 2)}
            for x in pool.streams
        ],
        "command": command(pool),
    }


def command(pool: Pool) -> str:
    typical = ",".join(f"{m}={s:.1f}" for m, s in pool.typical().items())
    timeouts = ",".join(f"{k}={v:.0f}" for k, v in pool.timeouts().items())
    base = [
        'python drain.py --amqp-url "$AMQP_URL"',
        "  --queue inference.jobs --park inference.jobs.parked",
        f"  --typical {typical}",
        f"  --timeout {timeouts}",
    ]
    return " \\\n".join([*base, f"  --every {advise.EVERY_S:.0f}"])


@lru_cache(maxsize=32)
def _sample_options(incident: str, settings_json: str) -> dict:
    return _options(sample_case(incident), Settings.model_validate_json(settings_json))


def _options(case: Case, s: Settings) -> dict:
    messages, now = case.dump.messages, case.past.now
    return advise.options(pool_for(case, s), messages, now, spare_for(case, s), s.ready_s, s.slo)


def options_for(r: CaseRequest, case: Case) -> dict:
    if r.dump is None:
        return _sample_options(r.incident or "", r.settings.model_dump_json())
    return _options(case, r.settings)


def rehearse(case: Case, s: Settings, steps: list[Step]) -> dict:
    pool, now = pool_for(case, s), case.past.now
    raw = [(h, p, i or f"no-id-{n}") for n, (h, p, i) in enumerate(case.dump.raw)]
    broker = drain.MemoryBroker(raw)
    before = Counter(x[2] for x in raw)
    verdicts = drain.classify(case.dump.messages, now, pool.typical(), pool.timeouts(), advise.EVERY_S)
    live = Counter(x[2] for x, v in zip(raw, verdicts, strict=True) if v is None)
    ledger = []
    for step in steps:
        killed, report = False, {}
        if step.do == "undo":
            report = drain.undo(broker)
        else:
            try:
                report = drain.run(
                    broker,
                    lambda: now,
                    pool.typical(),
                    pool.timeouts(),
                    margin=advise.EVERY_S,
                    kill_after=step.after if step.do == "kill" else None,
                )
            except drain.Killed:
                killed = True
                broker.drop_connection()
        queued, parked = Counter(broker.queue_ids()), Counter(broker.parked_ids())
        ledger.append(
            {
                "do": step.do,
                "killed": killed,
                "report": report,
                "queue": queued.total(),
                "parked": parked.total(),
                "lost": sum((before - (queued + parked)).values()),
                "both_places": sum((queued & parked).values()),
                "parked_twice": sum(n - before[i] for i, n in parked.items() if n > before[i]),
                "live_kept": sum((live & queued).values()),
                "live_doubled": sum(n - before[i] for i, n in queued.items() if n > before[i]),
            }
        )
    reasons = Counter(v for v in verdicts if v)
    already = sum(v is not None for v in drain.classify(case.dump.messages, now, pool.typical(), pool.timeouts()))
    return {
        "before": len(raw),
        "dead": sum(reasons.values()),
        "before_next_pass": sum(reasons.values()) - already,
        "live": live.total(),
        "reasons": [{"id": k, "label": t, "jobs": reasons[k]} for k, t in drain.REASONS.items()],
        "ledger": ledger,
    }


def follow_up(r: CaseRequest, case: Case) -> dict:
    a = r.alerts
    fired = after.alerts(case.past.minutes, a.depth_over, a.share_under, a.for_min)
    v, opts = view(case, r.settings), options_for(r, case)
    return {
        "alerts": fired,
        "rules": after.rules_yaml(a.depth_over, a.share_under, a.for_min),
        "note": after.note({"title": case.title}, v, opts, fired),
        "timeline": v["timeline"],
        "real": v["kind"] in ("feeds_itself", "shortage"),
    }


def own_plan(case: Case, r: CaseRequest) -> dict:
    x = r.levers
    levers = Levers(
        park=x.park == "once",
        park_every_s=advise.EVERY_S if x.park == "every" else None,
        retry_cap=None if x.retry_cap_pct is None else x.retry_cap_pct / 100,
        refuse=x.refuse_pct / 100,
        add_gpus=x.add_gpus,
        ready_s=r.settings.ready_s,
    )
    pool = pool_for(case, r.settings)
    o = advise.try_levers(pool, levers, case.dump.messages, case.past.now)
    return advise.outcome_row(o, pool, r.settings.slo)


@asynccontextmanager
async def lifespan(_: FastAPI):
    def warm() -> None:
        default = Settings().model_dump_json()
        for id_ in SAMPLES:
            for step in (sample_case, lambda i: _sample_options(i, default)):
                with work:
                    step(id_)
                # The first visitor wakes this app, so a request already waiting goes first.
                time.sleep(0.2)

    threading.Thread(target=warm, daemon=True).start()
    yield


app = FastAPI(title="Stuck GPU queue desk", lifespan=lifespan)


@app.exception_handler(BadInput)
async def bad_input(_: Request, e: BadInput) -> JSONResponse:
    return JSONResponse({"error": str(e)}, 422)


def _plain(errors: list) -> str:
    e = errors[0]
    where = " ".join(str(x) for x in e["loc"] if x != "body").replace("_", " ")
    return f"{where}: {e['msg']}".strip(": ")


@app.exception_handler(RequestValidationError)
async def invalid(_: Request, e: RequestValidationError) -> JSONResponse:
    return JSONResponse({"error": _plain(e.errors())}, 422)


async def read_request(request: Request) -> CaseRequest:
    body = bytearray()
    async for chunk in request.stream():
        body += chunk
        if len(body) > MAX_BODY:
            raise HTTPException(413, "Too large")
    try:
        return CaseRequest.model_validate_json(bytes(body))
    except ValidationError as e:
        raise BadInput(_plain(e.errors())) from None


async def answer(request: Request, fn) -> JSONResponse:
    r = await read_request(request)

    def job() -> str:
        if not work.acquire(timeout=30):
            raise HTTPException(409, "Busy")
        try:
            return json.dumps(fn(case_for(r), r), allow_nan=False)
        finally:
            work.release()

    return PlainTextResponse(await run_in_threadpool(job), media_type="application/json")


@app.exception_handler(HTTPException)
async def refused(_: Request, e: HTTPException) -> JSONResponse:
    text = {
        409: "Another visitor's queue is being worked out. Press the button again.",
        413: "The two files together are over 14 MB. Send the last half hour of the log.",
    }
    return JSONResponse({"error": text.get(e.status_code, str(e.detail))}, e.status_code)


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}


@app.get("/api/incidents")
async def incidents() -> list[dict]:
    return [{"id": s.id, "title": s.title} for s in SAMPLES.values()]


@app.post("/api/queue")
async def queue(request: Request):
    return await answer(request, lambda case, r: view(case, r.settings))


@app.post("/api/options")
async def ways_out(request: Request):
    return await answer(request, lambda case, r: options_for(r, case))


@app.post("/api/plan")
async def plan(request: Request):
    return await answer(request, own_plan)


@app.post("/api/rehearse")
async def rehearsal(request: Request):
    return await answer(request, lambda case, r: rehearse(case, r.settings, r.steps))


@app.post("/api/after")
async def next_time(request: Request):
    return await answer(request, lambda case, r: follow_up(r, case))


def _download(text: str, name: str, kind: str) -> PlainTextResponse:
    return PlainTextResponse(text, media_type=kind, headers={"content-disposition": f'attachment; filename="{name}"'})


@app.get("/api/drain.py")
def script() -> PlainTextResponse:
    return _download(Path(drain.__file__).read_text(), "drain.py", "text/x-python")


@app.get("/api/incidents/{id_}/{name}")
def sample_file(id_: str, name: Literal["queue.json", "jobs.jsonl"]) -> PlainTextResponse:
    if id_ not in SAMPLES:
        raise HTTPException(404, "No such incident")
    with work:
        dump_text, log_text = build(SAMPLES[id_])
    if name == "queue.json":
        return _download(dump_text, f"{id_}-queue.json", "application/json")
    return _download(log_text, f"{id_}-jobs.jsonl", "application/x-ndjson")


app.mount("/", StaticFiles(directory=STATIC, html=True), name="static")
