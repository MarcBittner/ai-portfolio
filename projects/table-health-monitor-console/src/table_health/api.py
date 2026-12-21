import os
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import data, detect

app = FastAPI(title="table-health-monitor-console")
DB = data.build()
FIRST_WD = data.START.weekday()
DEFAULT_SENSITIVITY = 0.5
RECENT_DAYS = 10

SENSITIVITY: dict[tuple[str, str], float] = {}
FEEDBACK: dict[str, dict] = {}


def anomaly_id(tbl: str, name: str, day: int) -> str:
    return f"{tbl}.{name}@{day}"


def _sens(tbl: str, name: str) -> float:
    return SENSITIVITY.get((tbl, name), DEFAULT_SENSITIVITY)


def _found(tbl: str, name: str, sensitivity: float) -> list[dict]:
    try:
        vals = data.series(DB, tbl, name)
    except KeyError as e:
        raise HTTPException(404, f"unknown metric {tbl}.{name}") from e
    out = []
    for a in detect.anomalies(vals, FIRST_WD, sensitivity):
        aid = anomaly_id(tbl, name, a["day"])
        out.append(
            {
                **a,
                "id": aid,
                "table": tbl,
                "metric": name,
                "date": data.day_label(a["day"]),
                "verdict": FEEDBACK.get(aid, {}).get("verdict"),
            }
        )
    return out


class SensitivityBody(BaseModel):
    sensitivity: float = Field(ge=0, le=1)


class FeedbackBody(BaseModel):
    verdict: str = Field(pattern="^(expected|issue)$")
    note: str = Field(default="", max_length=300)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/monitors")
def monitors():
    rows = []
    for m in data.metric_info(DB):
        sens = _sens(m["table"], m["metric"])
        found = _found(m["table"], m["metric"], sens)
        recent = [a for a in found if a["day"] >= data.DAYS - RECENT_DAYS]
        open_ = [a for a in recent if a["verdict"] is None]
        rows.append(
            {
                **m,
                "sensitivity": sens,
                "status": "alert" if open_ else "healthy",
                "open": len(open_),
                "recent": len(recent),
                "latest": data.series(DB, m["table"], m["metric"])[-1],
                "spark": data.series(DB, m["table"], m["metric"])[-28:],
            }
        )
    return {"monitors": rows, "feedback": feedback_summary()}


@app.get("/api/monitors/{tbl}/{name}")
def monitor(tbl: str, name: str, sensitivity: float | None = None):
    sens = _sens(tbl, name) if sensitivity is None else sensitivity
    if not 0 <= sens <= 1:
        raise HTTPException(422, "sensitivity must be between 0 and 1")
    found = _found(tbl, name, sens)
    vals = data.series(DB, tbl, name)
    b = detect.band(vals, FIRST_WD, sens)
    info = {(m["table"], m["metric"]): m["unit"] for m in data.metric_info(DB)}
    unit = info[(tbl, name)]
    return {
        "table": tbl,
        "metric": name,
        "unit": unit,
        "sensitivity": sens,
        "saved_sensitivity": _sens(tbl, name),
        "days": [data.day_label(i) for i in range(len(vals))],
        "values": vals,
        "lower": b["lower"],
        "upper": b["upper"],
        "expected": b["expected"],
        "threshold": b["threshold"],
        "anomalies": found,
    }


@app.put("/api/monitors/{tbl}/{name}")
def save_monitor(tbl: str, name: str, body: SensitivityBody):
    if (tbl, name) not in {(m["table"], m["metric"]) for m in data.metric_info(DB)}:
        raise HTTPException(404, f"unknown metric {tbl}.{name}")
    SENSITIVITY[(tbl, name)] = body.sensitivity
    return {"table": tbl, "metric": name, "sensitivity": body.sensitivity}


@app.get("/api/anomalies/{aid}/root-cause")
def root_cause(aid: str):
    try:
        head, day_s = aid.rsplit("@", 1)
        tbl, name = head.split(".", 1)
        day = int(day_s)
        seg_vals = data.segment_series(DB, tbl, name)
    except (ValueError, KeyError) as e:
        raise HTTPException(404, "unknown anomaly") from e
    if not seg_vals or not 0 <= day < data.DAYS:
        raise HTTPException(404, "unknown anomaly")
    rows = detect.segment_blame(seg_vals, FIRST_WD, day)
    top = rows[0]
    sentence = (
        f"{top['segment']} explains {round(top['share'] * 100)}% of the movement on "
        f"{data.day_label(day)} ({top['value']:.4g} against {top['expected']:.4g} expected)."
    )
    return {"id": aid, "date": data.day_label(day), "segments": rows, "summary": sentence}


@app.post("/api/anomalies/{aid}/feedback")
def feedback(aid: str, body: FeedbackBody):
    known = {a["id"] for m in data.metric_info(DB) for a in _found(m["table"], m["metric"], 1.0)}
    if aid not in known:
        raise HTTPException(404, "unknown anomaly")
    FEEDBACK[aid] = {"verdict": body.verdict, "note": body.note}
    return {"id": aid, **FEEDBACK[aid], "summary": feedback_summary()}


@app.delete("/api/feedback")
def reset_feedback():
    FEEDBACK.clear()
    SENSITIVITY.clear()
    return {"ok": True}


def feedback_summary() -> dict:
    expected = sum(1 for f in FEEDBACK.values() if f["verdict"] == "expected")
    issue = sum(1 for f in FEEDBACK.values() if f["verdict"] == "issue")
    hint = None
    if expected >= 2 and expected > issue:
        hint = "Most reviewed alerts were expected: lower the sensitivity on those monitors."
    return {"expected": expected, "issue": issue, "hint": hint}


STATIC = Path(os.environ.get("STATIC_DIR", "static"))
if STATIC.is_dir():
    app.mount("/assets", StaticFiles(directory=STATIC / "assets"), name="assets")

    @app.get("/{path:path}")
    def spa(path: str):
        f = STATIC / path
        return FileResponse(f if path and f.is_file() else STATIC / "index.html")

