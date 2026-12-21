from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .detect import CHECKS, evaluate
from .fleet import MINUTES, build_fleet
from .investigate import investigate

app = FastAPI(title="Hosting fleet health watch")
FLEET = build_fleet()
STATIC = Path(__file__).parent / "static"


def _at(minute: int | None) -> int:
    return MINUTES - 1 if minute is None else max(0, min(MINUTES - 1, minute))


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/api/fleet")
def fleet(minute: int | None = None) -> dict:
    t = _at(minute)
    alerts = evaluate(FLEET, t)
    by = {}
    for a in alerts:
        by.setdefault(a.server, []).append(a)
    servers = []
    for s in FLEET.values():
        sev = "ok"
        if s.id in by:
            sev = "critical" if any(a.severity == "critical" for a in by[s.id]) else "warning"
        servers.append({"id": s.id, "role": s.role, "status": sev, "cpu_pct": s.series["cpu_pct"][t], "mem_pct": s.series["mem_pct"][t],
                        "disk_pct": s.series["disk_pct"][t], "ttfb_ms": s.series["ttfb_ms"][t]})
    return {"minute": t, "minutes": MINUTES, "servers": servers, "alerts": [a.dict() for a in alerts],
            "checks": {k: {"label": v[0], "limit": v[1]} for k, v in CHECKS.items()}}


@app.get("/api/server/{sid}")
def server(sid: str, minute: int | None = None) -> dict:
    if sid not in FLEET:
        raise HTTPException(404, "unknown server")
    t = _at(minute)
    return {"id": sid, "role": FLEET[sid].role, "series": {k: v[: t + 1] for k, v in FLEET[sid].series.items() if any(v)}}


@app.get("/api/investigate")
def inv(alert_id: str, minute: int | None = None) -> dict:
    t = _at(minute)
    for a in evaluate(FLEET, t):
        if a.id == alert_id:
            return investigate(a, FLEET[a.server], t)
    raise HTTPException(404, "no such alert at this minute")


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
