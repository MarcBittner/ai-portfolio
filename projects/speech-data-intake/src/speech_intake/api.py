import json
import time
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, PlainTextResponse, Response

from .audio import measure, read_wav, write_wav
from .data import SOURCES, sample, synth
from .pipeline import REASONS, Rules, economics, faults, screen

MAX_UPLOAD = 6_000_000
app = FastAPI(title="Speech data intake", docs_url=None, redoc_url=None)


@lru_cache(maxsize=1)
def speed() -> float:
    audio, rate = synth("speed", "ok")
    t = time.perf_counter()
    for _ in range(3):
        measure(audio, rate)
    return 3 * len(audio) / rate / (time.perf_counter() - t)


def rules_from(
    min_rate: int = Query(16000, ge=8000, le=48000),
    min_snr_db: float = Query(15, ge=0, le=60),
    max_clipped_pct: float = Query(0.5, ge=0, le=100),
    max_silence_pct: float = Query(60, ge=0, le=100),
    require_license: bool = True,
) -> Rules:
    return Rules(min_rate, min_snr_db, max_clipped_pct, max_silence_pct, require_license=require_license)


def run(key: str, rules: Rules) -> list[dict]:
    if key not in SOURCES:
        raise HTTPException(404, "source: no such source")
    return screen(list(sample(key)), rules)


@app.get("/")
def index() -> FileResponse:
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/api/sources")
def sources() -> list[dict]:
    return [{"key": k, **{f: s[f] for f in ("name", "hours", "usd_per_hour")}} for k, s in SOURCES.items()]


@app.get("/api/run/{key}")
def run_source(key: str, request: Request, workers: int = Query(4, ge=1, le=500)) -> dict:
    rules = rules_from(**_args(request))
    rows = run(key, rules)
    s = SOURCES[key]
    why: dict[str, int] = {}
    for r in rows:
        for w in r["why"]:
            why[w] = why.get(w, 0) + 1
    return {
        "name": s["name"],
        "rows": rows,
        "rejected": [{"why": k, "text": REASONS[k], "clips": n} for k, n in sorted(why.items(), key=lambda x: -x[1])],
        "speed": round(speed()),
        **economics(rows, s["hours"], s["usd_per_hour"], speed(), workers),
    }


def _args(request: Request) -> dict:
    q = request.query_params
    try:
        a = {
            "min_rate": int(q.get("min_rate", 16000)),
            "min_snr_db": float(q.get("min_snr_db", 15)),
            "max_clipped_pct": float(q.get("max_clipped_pct", 0.5)),
            "max_silence_pct": float(q.get("max_silence_pct", 60)),
        }
    except ValueError as e:
        raise HTTPException(422, "rules: every limit must be a number") from e
    if not (8000 <= a["min_rate"] <= 48000 and 0 <= a["min_snr_db"] <= 60
            and 0 <= a["max_clipped_pct"] <= 100 and 0 <= a["max_silence_pct"] <= 100):
        raise HTTPException(422, "rules: a limit is out of range")
    return {**a, "require_license": q.get("require_license", "true") != "false"}


@app.get("/api/manifest/{key}")
def manifest(key: str, request: Request) -> PlainTextResponse:
    lines = [json.dumps(r) for r in run(key, rules_from(**_args(request))) if r["keep"]]
    return PlainTextResponse(
        "".join(x + "\n" for x in lines),
        headers={"Content-Disposition": f'attachment; filename="{key}-manifest.jsonl"',
                 "Cache-Control": "private, no-store"},
    )


@app.get("/api/clip/{key}/{number}")
def clip(key: str, number: int) -> Response:
    if key not in SOURCES:
        raise HTTPException(404, "source: no such source")
    mix = SOURCES[key]["mix"].split()
    if not 1 <= number <= len(mix):
        raise HTTPException(404, "number: no such clip")
    kind = mix[number - 1]
    if kind == "dup":
        first = mix.index("ok")
        audio, rate = synth(f"{key}-{first}", "ok")
        audio = [int(v * 0.6) for v in audio]
    else:
        audio, rate = synth(f"{key}-{number - 1}", kind)
    return Response(write_wav(audio, rate), media_type="audio/wav")


@app.post("/api/check")
async def check(request: Request) -> dict:
    """One WAV sent as the request body. It is measured in memory and not kept."""
    blob = bytearray()
    async for part in request.stream():
        blob += part
        if len(blob) > MAX_UPLOAD:
            raise HTTPException(413, "file: larger than 6 MB")
    try:
        m = measure(*read_wav(bytes(blob)))
    except ValueError as e:
        raise HTTPException(422, f"file: {e}") from e
    m.pop("print")
    bad = faults(m, "yours", rules_from(**_args(request)))
    return {"keep": not bad, "why": [REASONS[w] for w in bad], **m}
