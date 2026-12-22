from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import data, discovery, planning

app = FastAPI(title="AI capability pathway planner")
STATIC = Path(__file__).parent / "static"


class Row(BaseModel):
    note: int
    quote: str = Field(max_length=400)
    capability: str
    population: str
    level: int
    decision: str = ""
    measure: str = Field(default="", max_length=300)


class Notes(BaseModel):
    notes: list[str] = Field(min_length=1, max_length=12)


class Rows(BaseModel):
    rows: list[Row] = Field(max_length=12)


def checked(rows: list[Row]) -> list[dict]:
    for r in rows:
        if (r.capability not in data.CAPABILITIES or r.population not in data.POPULATIONS
                or r.level not in data.LEVELS or (r.decision and r.decision not in planning.DECISIONS)):
            raise HTTPException(422, f"Unknown value in note {r.note}")
    return [r.model_dump() for r in rows]


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/app.js")
def script():
    return FileResponse(STATIC / "app.js", media_type="text/javascript")


@app.get("/api/reference")
def reference():
    return {"employers": {k: {"name": n, "about": a, "notes": s} for k, (n, a, s) in data.EMPLOYERS.items()},
            "capabilities": {k: {"name": v[0], "tier": v[1], "measure": v[4]} for k, v in data.CAPABILITIES.items()},
            "populations": data.POPULATIONS, "levels": data.LEVELS, "tiers": data.TIERS,
            "decisions": planning.DECISIONS}


@app.post("/api/discover")
def discover(body: Notes):
    return discovery.extract([n.strip()[:400] for n in body.notes if n.strip()])


@app.post("/api/blueprint")
def blueprint(body: Rows):
    rows = checked(body.rows)
    return {"rows": [dict(r, **planning.coverage(r)) for r in rows], "blockers": planning.blockers(rows)}


@app.post("/api/blueprint/approve")
def approve(body: Rows):
    rows = checked(body.rows)
    if problems := planning.blockers(rows):
        raise HTTPException(409, problems)
    kept = [r for r in rows if r["decision"] != "out"]
    pathway = [{"population": label, "tiers": {t: sorted({
        f"{data.CAPABILITIES[r['capability']][0]} ({data.LEVELS[r['level']]}): "
        + ("new build" if r["decision"] == "develop" else
           ("adapted " if r["decision"] == "adapt" else "") + planning.coverage(r)["experience"])
        for r in kept if r["population"] == p and data.CAPABILITIES[r["capability"]][1] == t}) for t in data.TIERS}}
        for p, label in data.POPULATIONS.items() if any(r["population"] == p for r in kept)]
    return {"pathway": pathway, "measures": sorted({r["measure"].strip() for r in kept})}


@app.get("/api/portfolio")
def portfolio():
    return [planning.effectiveness(p) for p in data.PORTFOLIO]


@app.get("/api/roadmap")
def roadmap(demand: int = 3, edge: int = 2, value: int = 2, evidence: int = 2):
    weights = {"demand": demand, "edge": edge, "value": value, "evidence": evidence}
    if any(not 0 <= w <= 5 for w in weights.values()):
        raise HTTPException(422, "Weights run from 0 to 5")
    return planning.roadmap(weights)
