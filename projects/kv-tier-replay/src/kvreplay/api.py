import json
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse

from . import sim

HERE = Path(__file__).parent
MAX_BODY = 200_000
RANGES = {"hbm_gb": (0, 1000), "dram_gb": (0, 10_000), "nvme_gb": (0, 20_000), "nvme_gbps": (0.1, 200), "prefill_tps": (500, 500_000), "speed": (0.1, 10)}
app = FastAPI(title="KV tier replay", docs_url=None, redoc_url=None)


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(HERE / "static" / "index.html")


@lru_cache(maxsize=1)
def sample_csv() -> str:
    return sim.as_csv(sim.sample_trace())


@app.get("/api/sample")
def sample() -> dict:
    return {"trace": sample_csv()}


def config(body: dict) -> dict:
    cfg = dict(sim.DEFAULTS)
    for name, (low, high) in RANGES.items():
        value = body.get(name, cfg[name])
        if isinstance(value, bool) or not isinstance(value, int | float) or not low <= value <= high:
            raise sim.BadTrace(f"{name}: must be a number from {low} to {high}")
        cfg[name] = float(value)
    link = body.get("link", cfg["link"])
    if link not in tuple(sim.LINKS):
        raise sim.BadTrace("link: must be none, rdma or tcp")
    only = body.get("only_if_faster", cfg["only_if_faster"])
    if not isinstance(only, bool):
        raise sim.BadTrace("only_if_faster: must be true or false")
    return {**cfg, "link": link, "only_if_faster": only}


@app.post("/api/replay")
async def replay(request: Request) -> dict:
    raw = bytearray()
    async for chunk in request.stream():
        raw += chunk
        if len(raw) > MAX_BODY:
            raise HTTPException(413, "trace: too large for this demo (200 KB at most)")
    try:
        body = json.loads(bytes(raw))
        if not isinstance(body, dict):
            raise sim.BadTrace("body: must be a JSON object")
        text = body.get("trace") or sample_csv()
        if not isinstance(text, str):
            raise sim.BadTrace("trace: must be text")
        result = sim.compare(sim.parse_trace(text), config(body))
    except sim.BadTrace as exc:
        raise HTTPException(422, str(exc)) from exc
    except (ValueError, RecursionError) as exc:
        raise HTTPException(422, "body: not valid JSON") from exc
    return trim(result)


def trim(result: dict) -> dict:
    """Keeps the response small: the full detail of the slowest and first requests only."""
    details = {}
    for key, requests in result["details"].items():
        slow = sorted(range(len(requests)), key=lambda i: -requests[i]["ttft_s"])[:5]
        details[key] = {str(i + 1): requests[i] for i in sorted({*slow, *range(min(5, len(requests)))})}
        result.setdefault("slowest", {})[key] = [i + 1 for i in slow]
    return {**result, "details": details}
