from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

from .inventory import sample
from .paths import apply_fix, find_paths, rank_fixes
from .rules import posture_score, scan

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="cnapp-attack-path-desk")


class ScanIn(BaseModel):
    inventory: dict | None = None
    fixes: list[dict] = []


def _validate(inv: dict) -> dict:
    if not isinstance(inv.get("accounts"), list) or not isinstance(inv.get("resources"), list):
        raise HTTPException(422, "inventory needs 'accounts' and 'resources' lists")
    for r in inv["resources"]:
        if not isinstance(r, dict) or "id" not in r or "type" not in r or "account" not in r:
            raise HTTPException(422, "every resource needs id, type and account")
    return inv


def report(inv: dict) -> dict:
    findings = scan(inv)
    paths = find_paths(inv)
    return {"score": posture_score(findings), "findings": [f.as_dict() for f in findings],
            "paths": paths, "fix_order": rank_fixes(inv, findings, paths),
            "resources": len(inv["resources"]), "accounts": len(inv["accounts"])}


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/sample")
def get_sample():
    return sample()


@app.post("/api/scan")
def post_scan(body: ScanIn):
    inv = _validate(body.inventory if body.inventory is not None else sample())
    for fx in body.fixes:
        inv = apply_fix(inv, fx.get("rule", ""), fx.get("resource", ""))
    return JSONResponse(report(inv))


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")
