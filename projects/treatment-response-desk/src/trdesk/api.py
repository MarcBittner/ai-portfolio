import pickle
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse

from . import build, measure, model, pipeline

app = FastAPI(title="Treatment response desk")
STATIC = Path(__file__).parent / "static"


@lru_cache(maxsize=1)
def state():
    if build.ARTIFACT.exists():
        return pickle.loads(build.ARTIFACT.read_bytes())
    return build.build()


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/response")
def response(
    week: int = Query(24, ge=8, le=24),
    rule: str = "observed",
    strictness: float = Query(1.0, ge=0.6, le=1.4),
):
    if rule not in measure.MISSING_RULES:
        raise HTTPException(422, "unknown missing-visit rule")
    week -= week % 2
    return {"week": week, "rules": measure.MISSING_RULES,
            "rows": measure.response_table(state()["tables"], week, rule, strictness)}


@app.get("/api/augmentation")
def augmentation():
    return state()["augmentation"]


@app.get("/api/models")
def models():
    f = state()["fitted"]
    return {"ladder": f["ladder"], **f["evaluation"]}


@app.get("/api/review-list")
def review_list(week: int = Query(12, ge=3, le=21), diagnosis: str = ""):
    s = state()
    f = s["fitted"]
    rows = [r for r in f["test"] if r["week"] == week and (not diagnosis or r["diagnosis"] == diagnosis)]
    if not rows:
        return {"week": week, "patients": []}
    x = model.matrix(rows, f["cols"])
    p = f["model"].predict_proba(x)[:, 1]
    out = []
    for i in sorted(range(len(rows)), key=lambda i: -p[i])[:8]:
        r = rows[i]
        out.append({
            "patient": r["patient_id"], "diagnosis": r["diagnosis"], "failed_trials": r["failed_trials"],
            "risk": float(p[i]), "flag": bool(p[i] >= f["evaluation"]["flag_cut"]),
            "reasons": model.reasons(f["model"], f["cols"], x[i]),
            "data_note": "little device data: treat with caution" if r["wear_fraction"] < 0.45 else "",
        })
    return {"week": week, "patients": out}


@app.get("/api/patient/{patient_id}")
def patient(patient_id: int):
    s = state()
    rows = [r for r in s["rows"] if r["patient_id"] == patient_id]
    if not rows:
        raise HTTPException(404, "no such patient")
    keep = ("week", "score", "sleep_hours", "steps", "days_worn", "speech_rate")
    return {
        "patient": patient_id, "diagnosis": rows[0]["diagnosis"], "scale": rows[0]["scale"],
        "weeks": [{k: r[k] for k in keep} for r in rows],
        "events": [{"week": w, "kind": k} for p, w, k in s["tables"]["events"] if p == patient_id],
    }


@app.get("/api/phenotypes")
def phenotypes():
    return state()["phenotypes"]


@app.get("/api/device-change")
def device_change():
    return state()["device_change"]


@app.get("/api/sql")
def sql():
    return {"schema": pipeline.SCHEMA.strip(), "features": pipeline.FEATURES_SQL.strip()}
