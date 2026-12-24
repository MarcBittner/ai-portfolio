from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse

from . import change, firewall, wan

app = FastAPI(title="Site failover and firewall desk")
Many = Annotated[list[str] | None, Query()]
PAGE = Path(__file__).parent / "static" / "index.html"


def _check(values: list[str] | None, allowed: dict, what: str) -> tuple[str, ...]:
    bad = [v for v in values or [] if v not in allowed]
    if bad:
        raise HTTPException(422, f"unknown {what}: {bad[0]}")
    return tuple(dict.fromkeys(values or []))


@app.get("/")
def page() -> FileResponse:
    return FileResponse(PAGE)


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/api/options")
def options(fix: Many = None) -> dict:
    fixes = _check(fix, wan.FIXES, "fix")
    return {"failures": wan.failures(fixes), "fixes": wan.FIXES, "zones": firewall.ZONES, "ports": firewall.PORTS}


@app.get("/api/network")
def network(fail: Many = None, fix: Many = None) -> dict:
    fixes = _check(fix, wan.FIXES, "fix")
    failed = _check(fail, wan.failures(fixes), "failure")
    return {**wan.simulate(list(failed), fixes), "risks": wan.risk_scan(fixes)}


@app.get("/api/firewall")
def rules(fixed: bool = False) -> dict:
    return firewall.audit(fixed)


@app.get("/api/firewall/test")
def packet(src: str, dst: str, port: str, fixed: bool = False) -> dict:
    _check([src, dst], firewall.ZONES, "zone")
    _check([port], firewall.PORTS, "port")
    hit = firewall.decide(firewall.proposed(firewall.RULES) if fixed else firewall.RULES, src, dst, port)
    return {"action": hit.action if hit else "deny", "rule": hit.name if hit else None}


@app.get("/api/change")
def maintenance(target: str, fix: Many = None) -> dict:
    fixes = _check(fix, wan.FIXES, "fix")
    _check([target], wan.failures(fixes), "target")
    return change.plan(target, fixes)
