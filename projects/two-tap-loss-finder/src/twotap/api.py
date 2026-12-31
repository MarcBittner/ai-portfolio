from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, Response

from . import pcap
from .analyze import analyze
from .report import report
from .sim import BY_ID, CASES, captures

app = FastAPI(title="Two-tap loss finder", docs_url=None, redoc_url=None)
PAGE = Path(__file__).parent / "static" / "index.html"


def _case(case_id: str):
    if case_id not in BY_ID:
        raise HTTPException(404, f"case: no capture pair called {case_id!r}")
    return BY_ID[case_id]


@lru_cache(maxsize=16)
def _files(case_id: str, fixed: bool) -> tuple[bytes, bytes]:
    dc, office = captures(BY_ID[case_id], fixed)
    return pcap.write(dc), pcap.write(office)


@app.get("/")
def page():
    return FileResponse(PAGE, headers={"Cache-Control": "no-cache"})


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/cases")
def cases():
    return [{"id": c.id, "title": c.title, "ticket": c.ticket, "tenant": c.tenant, "carrier": c.carrier} for c in CASES]


@app.get("/api/analyse/{case_id}")
def analyse(case_id: str, fixed: bool = False):
    case = _case(case_id)
    dc, office = _files(case.id, fixed)
    result = analyze(pcap.read(dc), pcap.read(office))
    return {**result, "report": report(case, result), "packets": {"datacenter": len(pcap.read(dc)), "office": len(pcap.read(office))}}


@app.get("/api/capture/{case_id}/{side}.pcap")
def capture(case_id: str, side: str, fixed: bool = False):
    case = _case(case_id)
    if side not in ("datacenter", "office"):
        raise HTTPException(404, "side: use datacenter or office")
    data = _files(case.id, fixed)[0 if side == "datacenter" else 1]
    return Response(data, media_type="application/vnd.tcpdump.pcap",
                    headers={"Content-Disposition": f'attachment; filename="{case.id}-{side}.pcap"', "Cache-Control": "private, no-store"})
