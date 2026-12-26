"""HTTP layer. It keeps nothing: the page sends its whole state, so a restart loses nothing."""

import base64
import os
from pathlib import Path
from typing import Annotated, Literal

import numpy as np
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import ai, farm, results, rules, toy_model
from .cause import find_cause, plans
from .error_rates import replay
from .farm import CELLS, ENDPOINTS, GPUS, Change

STATIC = Path(__file__).parent / "static"
FRESH_SEEDS = 1000  # a plan is confirmed on seeds that had no part in choosing it
LOOK_FURTHER = 600

app = FastAPI(title="Image model regression gate", docs_url="/docs", redoc_url=None)

Cell = Literal[CELLS]
Part = Literal[farm.CHANGES]
Seeds = Literal[rules.ROUNDS]


class ChangeIn(BaseModel):
    attention: bool = True
    cache: Annotated[int, Field(ge=0, le=6)] = 4
    decode: bool = True

    def real(self):
        if self.cache == 1:
            raise HTTPException(422, "A step cache every 1st step would never run the model. Use 2 to 6, or 0 for off.")
        return Change(self.attention, self.cache, self.decode)


class Gate(BaseModel):
    change: ChangeIn = ChangeIn()
    allowed_loss: Annotated[float, Field(ge=0.5, le=20)] = 3.0


class RunIn(Gate):
    seeds: dict[Cell, Seeds] = {}


class CauseIn(Gate):
    upkeep: Annotated[float, Field(ge=0, le=10_000)] = 25.0


class ConfirmIn(Gate):
    holds: dict[Cell, list[Part]]


class CellIn(Gate):
    cell: Cell
    first_seed: Annotated[int, Field(ge=0, le=2000)] = 0


class ResultsIn(BaseModel):
    csv: Annotated[str, Field(max_length=1_000_000)]
    allowed_loss: Annotated[float, Field(ge=0, le=1000)] = 3.0


@app.exception_handler(RequestValidationError)
async def bad_request(_: Request, err: RequestValidationError):
    first = err.errors()[0]
    where = " ".join(str(p) for p in first["loc"] if p != "body")
    return JSONResponse({"detail": f"{where or 'request'}: {first['msg']}"}, 422)


def row(cell, change, verdict, allowed_loss):
    return {
        "cell": cell,
        "state": verdict.state,
        "reason": verdict.reason,
        "why": results.explain(verdict, allowed_loss),
        "n": verdict.n,
        "next": rules.next_round(verdict.n) if verdict.state == "more" else None,
        "loss": verdict.loss,
        "low": verdict.low,
        "high": verdict.high,
        "broken": verdict.broken,
        "range_used": verdict.range_used,
        "golden_moved": farm.golden_check(cell, change),
        "saved": farm.saved_per_day(cell, change),
        "ms_old": farm.picture_ms(cell, farm.MAIN),
        "ms_new": farm.picture_ms(cell, change),
        "runner_ms": farm.runner_ms(cell, change, verdict.n),
    }


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/setup")
def setup():
    return {
        "endpoints": [{"id": e.id, "name": e.name, "steps": e.steps} for e in ENDPOINTS.values()],
        "gpus": [{"id": g.id, "half": g.half, "usd_hour": g.usd_hour} for g in GPUS.values()],
        "cells": CELLS,
        "images_per_day": farm.IMAGES_PER_DAY,
        "rounds": rules.ROUNDS,
        "golden_seeds": farm.GOLDEN_SEEDS,
        "range_limit": rules.RANGE_LIMIT,
        "prompts": toy_model.PROMPTS,
        "model": bool(os.environ.get("LLM_GATEWAY_URL")),
        "sample": results_sample(),
    }


def results_sample():
    """A small file for the paste box: three pairs of the sample change, 8 seeds each."""
    lines = ["pair,seed,old,new"]
    for cell in ("base:H100", "upscale:A100", "turbo:L4"):
        old, new, _, _ = farm.scores(cell, Change(True, 4, True), 8)
        lines += [f"{cell},{i},{a:.1f},{b:.1f}" for i, (a, b) in enumerate(zip(old, new, strict=True))]
    return "\n".join(lines)


@app.post("/api/run")
def run(body: RunIn):
    change = body.change.real()
    verdicts = {c: farm.measure(c, change, body.seeds.get(c, rules.ROUNDS[0]), body.allowed_loss) for c in CELLS}
    return {
        "rows": [row(c, change, v, body.allowed_loss) for c, v in verdicts.items()],
        "overall": rules.overall(v.state for v in verdicts.values()),
        "matrix": results.next_matrix(verdicts),
        "fixed_ms": sum(farm.runner_ms(c, change, rules.ROUNDS[-1]) for c in CELLS),
    }


@app.post("/api/cause")
def cause(body: CauseIn):
    change = body.change.real()
    first = {c: farm.run_to_verdict(c, change, body.allowed_loss) for c in CELLS}
    stuck = {c: v for c, v in first.items() if v.state != "pass"}
    evidence = {
        c: {
            "steps": ENDPOINTS[c.split(":")[0]].steps,
            "half_precision_is": GPUS[c.split(":")[1]].half,
            "finding": results.explain(v, body.allowed_loss),
        }
        for c, v in stuck.items()
    }
    named, by = (
        ai.suspects(evidence, change.active()) if stuck and change.active() else ({}, "nobody: nothing is stuck")
    )
    pairs, drops = [], {}
    for c, v in stuck.items():
        gate = lambda ch, c=c: farm.run_to_verdict(c, ch, body.allowed_loss)
        drops[c], trials = find_cause(change, v, gate, named.get(c))
        pairs.append(
            {
                "cell": c,
                "finding": results.explain(v, body.allowed_loss),
                "drop": drops[c],
                "trials": [
                    {
                        "without": t["without"],
                        "state": t["verdict"].state,
                        "why": results.explain(t["verdict"], body.allowed_loss),
                        "n": t["verdict"].n,
                        "runner_ms": farm.runner_ms(c, change.without(t["without"]), t["verdict"].n),
                    }
                    for t in trials
                ],
            }
        )
    ranked, cut = plans(CELLS, change, drops, farm.saved_per_day, body.upkeep)
    return {"suspects_by": by, "pairs": pairs, "plans": ranked, "cut": cut}


@app.post("/api/confirm")
def confirm(body: ConfirmIn):
    """Judge every pair whose code the plan changes again, on seeds nobody has looked at yet."""
    change = body.change.real()
    rows = []
    for c in CELLS:
        shipped = change.without(body.holds.get(c, []))
        fresh = shipped != change
        verdict = farm.run_to_verdict(c, shipped, body.allowed_loss, FRESH_SEEDS if fresh else 0)
        rows.append(row(c, shipped, verdict, body.allowed_loss) | {"fresh": fresh, "parts": shipped.active()})
    state = rules.overall(r["state"] for r in rows)
    return {"rows": rows, "overall": state, "rollout": rollout(change, body.holds) if state == "pass" else None}


def rollout(change, holds):
    """The flags file that goes with the merge."""
    values = {"attention": "half", "cache": f"every_{change.cache}", "decode": "half"}
    off = {"attention": "full", "cache": "off", "decode": "full"}
    active = change.active()
    everywhere = {p for p in active if all(p in holds.get(c, []) for c in CELLS)}
    lines = ["defaults:"]
    lines += [f"  {p}: {off[p] if p in everywhere else values[p]}" for p in active]
    exceptions = [(c, [p for p in active if p in holds.get(c, []) and p not in everywhere]) for c in CELLS]
    exceptions = [(c, ps) for c, ps in exceptions if ps]
    if exceptions:
        lines.append("exceptions:")
        for c, ps in exceptions:
            endpoint, gpu = c.split(":")
            lines.append(f"  - {{endpoint: {endpoint}, gpu: {gpu}, " + ", ".join(f"{p}: {off[p]}" for p in ps) + "}")
    return "\n".join(lines) + "\n"


def _rgb(pixels):
    whole = np.nan_to_num(np.asarray(pixels, np.float32), nan=0.0)
    return base64.b64encode((np.clip(whole, 0, 1) * 255).round().astype(np.uint8).tobytes()).decode()


@app.post("/api/pictures")
def pictures(body: CellIn):
    """Eight seeds, both versions, as raw RGB bytes for a canvas."""
    change = body.change.real()
    index = body.first_seed // farm.BLOCK
    old, old_q, _, _ = farm.pictures(body.cell, farm.MAIN, index)
    new, new_q, new_broken, used = farm.pictures(body.cell, change, index)
    number = lambda q: None if np.isnan(q) else float(q)
    return {
        "side": toy_model.SIDE,
        "pictures": [
            {
                "seed": index * farm.BLOCK + i,
                "prompt": toy_model.PROMPTS[(index * farm.BLOCK + i) % len(toy_model.PROMPTS)],
                "old": _rgb(old[i]),
                "new": _rgb(new[i]),
                "old_quality": number(old_q[i]),
                "new_quality": number(new_q[i]),
                "broken": bool(new_broken[i]),
                "range_used": float(used[i]),
            }
            for i in range(farm.BLOCK)
        ],
    }


@app.post("/api/look-further")
def look_further(body: CellIn):
    return {"seed": farm.find_break(body.cell, body.change.real(), LOOK_FURTHER), "looked_at": LOOK_FURTHER}


@app.post("/api/error-rates")
def error_rates(body: CellIn):
    old, new, _, _ = farm.scores(body.cell, body.change.real(), rules.ROUNDS[-1])
    losses = [a - b for a, b in zip(old, new, strict=True) if a is not None and b is not None]
    if len(losses) < rules.ROUNDS[0]:
        raise HTTPException(422, "Too few whole pictures on this pair to replay the gate.")
    limit = body.allowed_loss
    return {
        "spread": float(np.std(losses, ddof=1)),
        "rates": replay(losses, limit, len(CELLS), [0, limit / 2, limit, limit * 1.5, limit * 2]),
    }


@app.post("/api/judge")
def judge_results(body: ResultsIn):
    try:
        pairs = results.parse(body.csv)
        verdicts = results.judge_all(pairs, body.allowed_loss)
    except results.BadResults as err:
        raise HTTPException(422, str(err)) from None
    return {
        "rows": [
            {
                "pair": p,
                "state": v.state,
                "reason": v.reason,
                "n": v.n,
                "loss": v.loss,
                "why": results.explain(v, body.allowed_loss, rerun=False),
            }
            for p, v in verdicts.items()
        ],
        "overall": rules.overall(v.state for v in verdicts.values()),
        "matrix": results.next_matrix(verdicts, pairs),
    }


@app.middleware("http")
async def no_store(request: Request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["cache-control"] = "private, no-store"
    else:
        response.headers.setdefault("cache-control", "no-cache")
    return response


app.mount("/", StaticFiles(directory=STATIC, html=True), name="static")
