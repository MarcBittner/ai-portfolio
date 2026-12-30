from pathlib import Path
from typing import Literal

import numpy as np
from fastapi import FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import analysis, data, note, trace

app = FastAPI(title="Test stand run review desk", version="1.0.0")
PAGE = Path(__file__).parent / "static" / "index.html"


class Decision(BaseModel):
    call: Literal["confirm", "dismiss"]
    reason: str = Field("", max_length=300)


class Verdict(BaseModel):
    run: str
    decisions: dict[str, Decision] = Field(default_factory=dict, max_length=50)


class Note(BaseModel):
    run: str
    text: str = Field(max_length=4000)


def _error(status, field, message):
    return JSONResponse({"error": {"field": field, "message": message}}, status)


@app.exception_handler(RequestValidationError)
async def _invalid(_, exc):
    first = exc.errors()[0]
    return _error(422, str(first["loc"][-1]), first["msg"])


@app.exception_handler(HTTPException)
async def _http(_, exc):
    field, message = exc.detail if isinstance(exc.detail, tuple) else ("path", str(exc.detail))
    return _error(exc.status_code, field, message)


def _run(run_id):
    if run_id not in data.RUNS:
        raise HTTPException(404, ("run", f"No run called {run_id[:20]}"))
    return run_id


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def page():
    return FileResponse(PAGE, headers={"Cache-Control": "no-cache"})


@app.get("/api/runs")
def runs():
    return [{"id": k, "unit": v["unit"], "title": v["title"], "date": v["date"],
             "reference": v.get("reference", False), "findings": len(analysis.findings(k))}
            for k, v in data.RUNS.items()]


@app.get("/api/runs/{run_id}")
def run(run_id: str):
    t, ch = data.channels(_run(run_id))
    step = data.RATE_HZ * 2
    series = {}
    for key, c in data.CHANNELS.items():
        # Min and max per bucket, so a short spike survives the thinning.
        blocks = ch[key].reshape(-1, step)
        lost = np.isnan(blocks).all(axis=1)
        safe = np.where(lost[:, None], 0.0, blocks)
        series[key] = {"label": c["label"], "unit": c["unit"], "lo": c["lo"], "hi": c["hi"],
                       "min": [None if g else round(float(v), 2) for g, v in zip(lost, np.nanmin(safe, axis=1), strict=True)],
                       "max": [None if g else round(float(v), 2) for g, v in zip(lost, np.nanmax(safe, axis=1), strict=True)]}
    orders = analysis.order_amplitudes(run_id)
    bursts, shaft = data.vibration(run_id)
    worst = int(np.argmax(orders["sub"]))
    freq, amp = analysis.spectrum(bursts[worst])
    keep = freq <= 1200
    return {"id": run_id, **{k: data.RUNS[run_id][k] for k in ("unit", "title", "date")},
            "seconds": data.SECONDS, "samples": int(t.size * len(ch)), "series": series,
            "vibration": {"times": list(data.VIB_TIMES), "orders": orders, "limit": analysis.SUBSYNC_LIMIT_G,
                          "at_s": data.VIB_TIMES[worst], "shaft_hz": float(shaft[worst]),
                          "freq": [round(float(v)) for v in freq[keep]], "amp": [round(float(v), 4) for v in amp[keep]]},
            "findings": analysis.findings(run_id), "note": note.write(run_id)}


@app.post("/api/verdict")
def verdict(body: Verdict):
    try:
        return analysis.verdict(_run(body.run), {k: d.model_dump() for k, d in body.decisions.items()})
    except ValueError as e:
        raise HTTPException(422, e.args) from e


@app.get("/api/units/{serial}")
def unit(serial: str, new_release: bool = False):
    found = trace.unit(serial, new_release)
    if not found:
        raise HTTPException(404, ("serial", f"No unit called {serial[:20]}"))
    return {**found, "new_release": trace.NEW_RELEASE}


@app.get("/api/sample-draft")
def draft():
    return {"run": "R-102", "text": note.sample_draft()}


@app.post("/api/note/check")
def check(body: Note):
    return note.check(_run(body.run), body.text)
