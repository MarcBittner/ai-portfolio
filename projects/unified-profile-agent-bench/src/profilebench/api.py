from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import agent, insights, suite
from .resolve import DEFAULT_RULES, RULES, resolve, score

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="Unified profile agent bench")


class Ruleset(BaseModel):
    rules: list[str] = Field(default_factory=lambda: list(DEFAULT_RULES), max_length=10)


class Call(Ruleset):
    utterance: str = Field(min_length=1, max_length=300)
    caller: str = Field(default="", max_length=30)


def build(rules: list[str]):
    unknown = set(rules) - set(RULES)
    if unknown:
        raise HTTPException(422, f"unknown match rule: {', '.join(sorted(unknown))}")
    profiles = resolve(rules)
    return profiles, insights.build(profiles)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/config")
def config():
    return {"rules": [{"id": k, "label": v[0], "on": k in DEFAULT_RULES} for k, v in RULES.items()],
            "topics": [{"name": n, "instructions": t["instructions"], "actions": t["actions"]}
                       for n, t in agent.TOPICS.items()],
            "insight_sql": insights.INSIGHT_SQL, "segment_sql": insights.SEGMENT_SQL}


@app.post("/api/resolve")
def resolve_profiles(body: Ruleset):
    profiles, db = build(body.rules)
    stats = {r["profile_id"]: r for r in insights.rows(db, "SELECT * FROM insight")}
    return {"score": score(profiles), "profiles": [p | stats[p["id"]] for p in profiles],
            "segment": [r | {"name": next(p["name"] for p in profiles if p["id"] == r["profile_id"])}
                        for r in insights.rows(db, insights.SEGMENT_SQL)]}


@app.post("/api/agent")
def call_agent(body: Call, request: Request):
    profiles, db = build(body.rules)
    got = agent.run(body.utterance, body.caller, profiles, db)
    visitor = request.client.host if request.client else "local"
    got["answer"], got["wording"] = agent.rephrase(got["answer"], visitor)
    return got


@app.post("/api/tests")
def run_tests(body: Ruleset):
    profiles, db = build(body.rules)
    results = suite.run(profiles, db)
    return {"passed": sum(r["passed"] for r in results), "total": len(results), "results": results}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
