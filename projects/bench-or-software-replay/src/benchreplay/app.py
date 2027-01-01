"""The page and its few routes. Nothing a visitor does is stored."""

from functools import cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import count, engine, prepared, replay, report

STATIC = Path(__file__).parent / "static"
BEFORE_US, AFTER_US = 15_000, 52_000
# Where the virtual hardware step cuts the power, and how long its messages take.
VIRTUAL_MOMENT, VIRTUAL_MESSAGE_US = 74, 520

app = FastAPI(title="Bench or software replay", docs_url=None, redoc_url=None, openapi_url=None)


def _run(key: str) -> prepared.Run:
    if key not in prepared.BY_KEY:
        raise HTTPException(404, "No such run.")
    return prepared.BY_KEY[key]


@cache
def verdict(key: str) -> replay.Verdict:
    return replay.check(prepared.recording_of(key))


def _step(name: str, wait_us: int, two_us: int) -> dict:
    red = wait_us > engine.LIMIT_US or two_us > 0
    value = "two in command" if two_us else report.ms(wait_us)
    return {"name": name, "passed": not red, "value": value}


def _steps(v: replay.Verdict) -> list[dict]:
    sim = engine.play(v.build, engine.Bench(engine.moment_cut(0)))
    times = [c * engine.CYCLE_US + at for c in range(engine.CYCLES) for at in (1000, 1600, 5300, 5500)]
    slower = dict.fromkeys(times, VIRTUAL_MESSAGE_US)
    virtual = engine.play(
        v.build, engine.Bench(engine.moment_cut(VIRTUAL_MOMENT), delay_ab=slower, delay_av=slower, delay_bv=slower)
    )
    return [
        _step("Simulation", sim.wait_us, sim.two_us),
        _step("Virtual hardware", virtual.wait_us, virtual.two_us),
        _step("Real bench", v.recorded.wait_us, v.recorded.two_us),
    ]


def _picture(play: engine.Play, cut_us: int) -> dict:
    """The part of one play around the power cut, in ms from the cut."""

    def near(t):
        return -BEFORE_US <= t - cut_us <= AFTER_US

    def rel(t):
        return round((t - cut_us) / 1000, 2)

    takeover = next((t for t, _, on in play.b_looks if on), None)
    return {
        "a": [[rel(t), kind] for t, kind in play.a_sends if near(t)],
        "looks": [[rel(t), silent] for t, silent, on in play.b_looks if near(t) and (takeover is None or t <= takeover)],
        "takeover": None if takeover is None else rel(takeover),
        "b": [rel(t) for t in play.b_sends if near(t)],
        # One stamp before the window keeps the valve's line whole at the left edge.
        "valve": [[rel(s), who] for s, who, _ in play.valve if -BEFORE_US - engine.CYCLE_US <= s - cut_us <= AFTER_US + engine.CYCLE_US],
        "wait": round(play.wait_us / 1000, 1),
        "two": round(play.two_us / 1000, 1),
        "red": play.red,
    }


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/runs")
def runs() -> list[dict]:
    out = []
    for run in prepared.RUNS:
        v = verdict(run.key)
        out.append(
            {
                "key": run.key,
                "label": f"{run.when}, bench {v.bench_no}, build {v.build}: "
                + ("two in command" if v.recorded.two_us else report.ms(v.recorded.wait_us)),
                "build": v.build,
                "released": v.released,
                "steps": _steps(v),
            }
        )
    return out


@app.post("/api/runs/{key}/check")
def check(key: str) -> dict:
    _run(key)
    v = verdict(key)
    replayed = None
    if v.answer != "cannot":
        replayed = _picture(v.as_recorded, v.cut_us)
    return {
        "answer": v.answer,
        "sentence": report.sentence(v),
        "goes_to": report.goes_to(v),
        "evidence": report.evidence(v),
        "moment": v.moment,
        "replayed": replayed,
        "moments": [_picture(p, engine.moment_cut(m)) for m, p in enumerate(engine.all_moments(v.build))],
    }


@app.get("/api/summary")
def summary() -> dict:
    return {"weekend": count.weekend(), "trial": count.trial()}


@app.get("/api/runs/{key}/recording.bin")
def recording(key: str) -> Response:
    _run(key)
    headers = {"Content-Disposition": f'attachment; filename="recording-{key}.bin"'}
    return Response(prepared.recording_of(key), media_type="application/octet-stream", headers=headers)


@app.get("/api/runs/{key}/note.txt")
def note(key: str) -> Response:
    run = _run(key)
    headers = {"Content-Disposition": f'attachment; filename="note-{key}.txt"'}
    return Response(report.note(verdict(key), run.when), media_type="text/plain; charset=utf-8", headers=headers)


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
