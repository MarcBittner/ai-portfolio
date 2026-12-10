from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import evalrun, llm, note, pin, plan, scan
from .companies import COMPANIES

app = FastAPI(title="inherited-codebase-first-weeks")
STATIC = Path(__file__).parent / "static"


class Pasted(BaseModel):
    paths: str = Field(max_length=20_000)


def company_or_404(key: str) -> dict:
    if key not in COMPANIES:
        raise HTTPException(404, "unknown company")
    return COMPANIES[key]


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health() -> dict:
    return {"ok": True, "model_gateway": llm.enabled()}


@app.get("/api/companies")
def companies() -> list[dict]:
    return [{"id": k, "name": c["name"], "stack": c["stack"], "team": c["team"],
             "request": pin.RULES[k].request, "files": sorted(c["files"])} for k, c in COMPANIES.items()]


@app.get("/api/companies/{key}/plan")
def company_plan(key: str) -> dict:
    c = company_or_404(key)
    gaps = scan.scan(c["files"], c["next_module"])
    return {"gaps": gaps, "weeks": plan.plan(gaps, c["backlog"])}


@app.post("/api/scan-paths")
def scan_paths(body: Pasted) -> dict:
    files = {p.strip().removeprefix("./"): "" for p in body.paths.splitlines()[:2000] if p.strip()}
    if not files:
        raise HTTPException(422, "paste at least one file path")
    # Paths alone cannot show a committed secret or what a CI file runs, so those two are not judged.
    gaps = [g for g in scan.scan(files) if g["id"] != "secrets" and g["title"] != "CI builds but runs no tests"]
    return {"files": len(files), "gaps": gaps, "weeks": plan.plan(gaps, [])}


@app.get("/api/companies/{key}/patches/{patch}")
def patch_review(key: str, patch: str) -> dict:
    company_or_404(key)
    if patch not in pin.RULES[key].patches:
        raise HTTPException(404, "unknown patch")
    return {"today_source": pin.inspect.getsource(pin.RULES[key].today), **pin.review(key, patch)}


@app.post("/api/companies/{key}/note")
def gm_note(key: str, request: Request) -> dict:
    c = company_or_404(key)
    weeks = plan.plan(scan.scan(c["files"], c["next_module"]), c["backlog"])
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    return note.write(c, weeks, visitor=visitor)


@app.get("/api/eval")
def eval_report() -> dict:
    return evalrun.run()
