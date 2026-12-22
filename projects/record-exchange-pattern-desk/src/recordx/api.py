import os
from pathlib import Path

import strawberry
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from strawberry.fastapi import GraphQLRouter

from .data import PODS
from .engine import CHANGES, impact, pod_summary, run


@strawberry.type
class Totals:
    requests: int
    delivered: int
    wrong_patient: int
    missed: int
    duplicates: int
    lost: int
    extra_fields: int
    exposed: int
    no_consent: int
    safe: bool


@strawberry.type
class PodResult:
    key: str
    name: str
    totals: Totals


@strawberry.type
class Query:
    @strawberry.field
    def pods(self, shared: bool = False) -> list[PodResult]:
        return [PodResult(key=k, name=p.name, totals=Totals(**run(k, shared)["totals"])) for k, p in PODS.items()]


app = FastAPI(title="Record exchange pattern desk")
app.include_router(GraphQLRouter(strawberry.Schema(query=Query)), prefix="/graphql")


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/pods")
def pods() -> list[dict]:
    return [pod_summary(p) for p in PODS.values()]


@app.get("/api/pods/{key}/run")
def run_pod(key: str, shared: bool = False) -> dict:
    if key not in PODS:
        raise HTTPException(404, "unknown pod")
    return run(key, shared)


@app.get("/api/changes")
def changes() -> list[dict]:
    return [{"key": k, "title": c["title"], "why": c["why"]} for k, c in CHANGES.items()]


@app.get("/api/changes/{key}/impact")
def change_impact(key: str) -> dict:
    if key not in CHANGES:
        raise HTTPException(404, "unknown change")
    return impact(key)


dist = Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web" / "dist"))
if dist.is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True), name="web")
