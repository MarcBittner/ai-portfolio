import json
import queue
import threading
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .experiment import APPROVE, LABEL_WAIT, PRESETS, TEST_DAYS, TRAIN_DAYS, WINDOWS, Experiment, day_text
from .replay import FeatureError
from .sample import DAYS, HOLDOUT_RATE

STATIC = Path(__file__).parent / "static"
MAX_WAITING = 8

app = FastAPI(title="Fraud feature replay gate")
_ready = threading.Lock()
_experiment: Experiment | None = None
_places = threading.BoundedSemaphore(MAX_WAITING)


def experiment() -> Experiment:
    global _experiment
    with _ready:
        if _experiment is None:
            _experiment = Experiment()
    return _experiment


# /health has to answer before the sample log is built, so the first page view does not wait for a cold start twice.
threading.Thread(target=experiment, daemon=True).start()


class Run(BaseModel):
    sql: str = Field(max_length=20_000)
    window: Literal[tuple(WINDOWS)] = "settled"
    approve: Literal[tuple(round(a * 100) for a in APPROVE)] = 96
    replay: bool = True


@app.exception_handler(RequestValidationError)
def bad_request(_: Request, e: RequestValidationError):
    if e.errors()[0]["type"] == "string_too_long":
        return JSONResponse({"error": "The query is longer than 6,000 characters."}, 422)
    where = e.errors()[0]["loc"][-1]
    return JSONResponse({"error": f"The request is not complete: check {where}."}, 422)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/setup")
def setup():
    windows = []
    for name, start in WINDOWS.items():
        windows.append({"id": name, "label": f"{day_text(start)} to {day_text(start + TEST_DAYS - 1)}",
                        "train": f"{day_text(start - LABEL_WAIT - TRAIN_DAYS)} to {day_text(start - LABEL_WAIT - 1)}"})
    return {"presets": PRESETS, "windows": windows, "approve": [round(a * 100) for a in APPROVE],
            "label_wait": LABEL_WAIT, "holdout": HOLDOUT_RATE, "loaded_until": day_text(DAYS - 1),
            "day_zero": day_text(0)}


@app.post("/api/run")
def run(body: Run):
    """One JSON object a line: day and days while it works (0 of 0 while another run is ahead), then result or error."""
    if not _places.acquire(blocking=False):
        return JSONResponse({"error": "Too many replays are waiting. Try again in a minute."}, 429)
    lines: queue.Queue = queue.Queue()

    def work():
        try:
            result = experiment().run(body.sql, body.window, body.approve / 100, body.replay,
                                      lambda day, days: lines.put({"day": day, "days": days}))
            lines.put({"result": result})
        except FeatureError as e:
            lines.put({"error": str(e)})
        except Exception:
            lines.put({"error": "The run failed on our side. Press Reset sample data and try again."})
            raise
        finally:
            _places.release()
            lines.put(None)

    threading.Thread(target=work, daemon=True).start()

    def stream():
        while (line := lines.get()) is not None:
            yield json.dumps(line) + "\n"

    return StreamingResponse(stream(), media_type="application/x-ndjson",
                             headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})


@app.get("/")
def page():
    return FileResponse(STATIC / "index.html", headers={"Cache-Control": "no-cache"})


app.mount("/static", StaticFiles(directory=STATIC), name="static")
