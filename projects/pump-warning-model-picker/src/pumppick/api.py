"""Serves the page. Every visitor's limits travel with the request, so nothing is shared."""

import json
import math
import os
import tempfile
import time
from contextlib import asynccontextmanager
from pathlib import Path

import joblib
import numpy as np
from fastapi import FastAPI, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import data, judge, train

STATIC = Path(__file__).parent / "static"
FIRST = {"alarms": 4, "seen": 8, "ms": 5.0}
TOUR = {"changed": FIRST | {"seen": 9}, "nobody": FIRST | {"seen": 9, "alarms": 3}}
TIMED_CALLS = 300


def time_one_at_a_time(models, rows):
    """Median and 95th percentile, in milliseconds, of single-reading answers per model."""
    for model in models.values():
        for row in rows[:20]:
            model.predict(row)
    taken = {key: [] for key in models}
    # Models take turns, so that a busy moment on the host falls on all of them alike.
    for i in range(TIMED_CALLS):
        row = rows[i % len(rows)]
        for key, model in models.items():
            start = time.perf_counter()
            model.predict(row)
            taken[key].append((time.perf_counter() - start) * 1000)
            # A pause, so that a CPU quota on the host does not count as the model being slow.
            time.sleep(0.002)
    return {k: (float(np.median(v)), float(np.percentile(v, 95))) for k, v in taken.items()}


def load(folder):
    found = json.loads((folder / "results.json").read_text())
    sample = np.array(found["sample"])
    rows = [sample[i : i + 1] for i in range(len(sample))]
    part = data.Rows(sample, np.arange(len(sample)) % 2, None, None, [])
    models = {}
    for key in train.MODELS:
        # Our own file from the build step, never one a visitor sent.
        model = joblib.load(folder / f"{key}.joblib")
        threshold = found["table"][str(FIRST["alarms"])][key]["threshold"]
        models[key] = train.thresholded(model, threshold, part)
    times = time_one_at_a_time(models, rows)
    table = {}
    for limit, measured in found["table"].items():
        table[int(limit)] = []
        for order, (key, (name, plain, _)) in enumerate(train.MODELS.items()):
            m = measured[key]
            median, slow = times[key]
            # Rounded against the model, so a shown number never contradicts its verdict.
            table[int(limit)].append(m | {
                "key": key, "order": order, "name": name, "plain": plain,
                "kb": round(found["kb"][key], 1),
                "seen": math.floor(m["seen"] * 10) / 10,
                "alarms": math.ceil(round(m["alarms"] * 10, 6)) / 10,
                "ms": math.ceil(slow * 100) / 100,
                "ms_median": math.ceil(median * 100) / 100,
            })
    return table, found


def reason(verdict, models, limits):
    by = {m["key"]: m for m in models}
    m = by[verdict["pick"]]
    first = (
        f"On pumps it had never seen, the {m['name'].lower()} model warned ahead of "
        f"{m['caught']} of {m['failures']} failures, with {m['alarms']:g} false alarms a week."
    )
    others = [f"the {by[k]['name'].lower()} model" for k in verdict["tie"] if k != m["key"]]
    passing = [x for x in models if x["key"] != m["key"] and not judge.misses(x, limits)]
    if others:
        second = (
            f"{' and '.join(others).capitalize()} also "
            f"{'meets' if len(others) == 1 else 'meet'} all three limits, but with so few "
            "failures the difference could be luck, so take the simpler one."
        )
    elif passing:
        second = "It meets all three limits and catches clearly more than the others that do."
    else:
        second = "It is the only one of the three that meets all of your limits."
    return [first, second]


def create_app(folder=None):
    state = {}

    @asynccontextmanager
    async def lifespan(_):
        where = folder or os.environ.get("ARTIFACTS")
        if not where or not (Path(where) / "results.json").exists():
            where = tempfile.mkdtemp()
            train.build(where)
        state["table"], state["found"] = load(Path(where))
        yield

    app = FastAPI(title="Pump warning model picker", lifespan=lifespan)

    @app.get("/health")
    def health():
        return {"ok": True}

    @app.get("/api/case")
    def case():
        found = state["found"]
        return {"first": FIRST, "tour": TOUR, "parts": found["parts"],
                "inputs": len(found["features"])}

    @app.get("/api/answer")
    def answer(
        alarms: int = Query(ge=min(train.ALARM_LIMITS), le=max(train.ALARM_LIMITS)),
        seen: int = Query(ge=1, le=10),
        ms: float = Query(ge=0.05, le=100, allow_inf_nan=False),
    ):
        limits = {"alarms": alarms, "seen": seen, "ms": ms}
        table = state["table"]
        verdict = judge.decide(table, limits)
        models = [m | {"misses": judge.misses(m, limits)} for m in table[alarms]]
        out = {"pick": verdict["pick"], "gives": verdict["gives"], "models": models,
               "limits": limits, "reason": [], "caution": ""}
        if verdict["pick"]:
            picked = next(m for m in models if m["key"] == verdict["pick"])
            out["reason"] = reason(verdict, table[alarms], limits)
            if picked["seen_lo"] < seen:
                out["caution"] = (
                    f"Only {picked['failures']} failures were there to test on, so on new "
                    f"pumps it could warn as few as {math.floor(picked['seen_lo'])} of 10."
                )
        return out

    @app.get("/")
    def page():
        return FileResponse(STATIC / "index.html")

    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    return app
