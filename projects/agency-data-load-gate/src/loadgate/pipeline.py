"""Ingest, schema check, quality checks, publish. Stage names match azure/adf-pipeline.json."""

import hashlib
import re
from typing import Any

import numpy as np
import pandas as pd

from . import sample

STAGES = ["ingest_raw", "enforce_schema", "check_quality", "publish_curated"]
SCHEMA = ["inspection_id", "facility_id", "inspected_on", "score", "violations"]
HOLD_ABOVE = 0.05

PHONE = re.compile(r"\b\d{3}-\d{3}-\d{4}\b")
EMAIL = re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.]+\b")
NAME = re.compile(r"(?<!\d )\b[A-Z]\. [A-Z][a-z]+\b")
DUE = re.compile(r"follow[- ]up(?: required)? within (\d+) days", re.I)


def redact(text: str) -> str:
    return NAME.sub("[name]", EMAIL.sub("[email]", PHONE.sub("[phone]", text)))


def extract_notes(notes: list[dict[str, str]]) -> pd.DataFrame:
    frame = pd.DataFrame(notes)
    frame["follow_up_days"] = frame["text"].str.extract(DUE)[0].astype("Int64")
    frame["corrected_on_site"] = frame["text"].str.contains("corrected on site", case=False)
    frame["text"] = frame["text"].map(redact)
    return frame


def schema_drift(frame: pd.DataFrame) -> dict[str, list[str]]:
    return {
        "missing": [c for c in SCHEMA if c not in frame.columns],
        "unexpected": [c for c in frame.columns if c not in SCHEMA],
    }


def check_rows(frame: pd.DataFrame, facilities: pd.DataFrame, month: str) -> pd.Series:
    """First failed rule per row, or an empty string for a row that passes."""
    score = pd.to_numeric(frame["score"], errors="coerce")
    count = pd.to_numeric(frame["violations"], errors="coerce")
    date = pd.to_datetime(frame["inspected_on"], format="%Y-%m-%d", errors="coerce")
    active = facilities.set_index("facility_id")["active"]
    rules = [
        (frame["inspection_id"].duplicated(), "duplicate inspection_id"),
        (~frame["facility_id"].isin(active.index), "facility_id not in the registry"),
        (frame["facility_id"].map(active) == 0, "facility is closed in the registry"),
        (date.isna(), "inspected_on is not a YYYY-MM-DD date"),
        (date.notna() & (date.dt.strftime("%Y-%m") != month), "inspected_on outside the delivery month"),
        (frame["score"] == "", "score is empty"),
        (score.isna(), "score is not a number"),
        (~score.between(0, 100), "score outside 0 to 100"),
        (count.isna() | (count < 0), "violations is not a count"),
    ]
    return pd.Series(np.select([r[0] for r in rules], [r[1] for r in rules], default=""), index=frame.index)


def features(good: pd.DataFrame, facilities: pd.DataFrame) -> pd.DataFrame:
    """One model-ready row per facility."""
    typed = good.assign(score=good["score"].astype(float), violations=good["violations"].astype(int))
    table = typed.groupby("facility_id").agg(
        inspections=("score", "size"),
        mean_score=("score", "mean"),
        min_score=("score", "min"),
        violations=("violations", "sum"),
        last_inspected=("inspected_on", "max"),
    )
    table = table.join(facilities.set_index("facility_id")[["name", "county", "kind", "capacity"]])
    table["violations_per_100_capacity"] = 100 * table["violations"] / table["capacity"]
    spread = table["mean_score"].std(ddof=0)
    table["score_z"] = (table["mean_score"] - table["mean_score"].mean()) / (spread or 1)
    return table.round(2).reset_index()


def digest(frame: pd.DataFrame) -> str:
    return hashlib.sha256(frame.to_csv(index=False).encode()).hexdigest()[:12]


def run(key: str, apply_mapping: bool = False, released_by: str = "", reason: str = "") -> dict[str, Any]:
    if key not in sample.DELIVERIES:
        raise KeyError(key)
    raw = sample.delivery(key)
    facilities = pd.read_sql_query("SELECT facility_id, name, county, kind, capacity, active FROM facility", sample.registry())
    result: dict[str, Any] = {
        "delivery": key,
        "label": sample.DELIVERIES[key],
        "rows_received": len(raw),
        "raw_sha256": digest(raw),
        "stages": [{"name": "ingest_raw", "status": "done", "detail": f"{len(raw)} rows and {len(sample.notes(key))} inspector notes stored unchanged"}],
        "quarantine": [],
        "features": [],
        "notes": [],
        "drift": None,
    }
    audit = [f"ingest_raw: {len(raw)} rows, sha256 {result['raw_sha256']}"]

    def finish(status: str, message: str) -> dict[str, Any]:
        done = {s["name"] for s in result["stages"]}
        result["stages"] += [{"name": n, "status": "not run", "detail": ""} for n in STAGES if n not in done]
        audit.append(f"result: {status}. {message}")
        result.update(status=status, message=message, audit=audit)
        return result

    drift = schema_drift(raw)
    if drift["missing"]:
        mapping = {new: old for old, new in sample.RENAMES.items() if new in raw.columns}
        if not apply_mapping:
            result["drift"] = {**drift, "proposed_mapping": mapping}
            result["stages"].append({"name": "enforce_schema", "status": "held", "detail": f"missing columns: {', '.join(drift['missing'])}"})
            return finish("held", "The file does not match the schema. Nothing was loaded.")
        raw = raw.rename(columns=mapping)
        audit.append("enforce_schema: applied column mapping " + ", ".join(f"{a} to {b}" for a, b in mapping.items()))
    result["stages"].append({"name": "enforce_schema", "status": "done", "detail": f"{len(SCHEMA)} of {len(SCHEMA)} required columns present"})

    reasons = check_rows(raw, facilities, sample.MONTH[key])
    bad = raw[reasons != ""]
    good = raw[reasons == ""]
    share = len(bad) / len(raw)
    result["quarantine"] = [
        {"line": int(i) + 2, **row, "reason": reasons[i]} for i, row in zip(bad.index, bad.to_dict("records"), strict=True)
    ]
    result["rows_passed"], result["rows_quarantined"] = len(good), len(bad)
    detail = f"{len(bad)} of {len(raw)} rows failed ({share:.1%}); the hold limit is {HOLD_ABOVE:.0%}"
    audit.append(f"check_quality: {detail}")
    released = bool(released_by.strip() and reason.strip())
    if share > HOLD_ABOVE and not released:
        result["stages"].append({"name": "check_quality", "status": "held", "detail": detail})
        return finish("held", "Too many rows failed, so nothing is published for analysts.")
    if share > HOLD_ABOVE:
        audit.append(f"check_quality: released by {released_by.strip()[:60]}: {reason.strip()[:200]}")
    result["stages"].append({"name": "check_quality", "status": "done", "detail": detail})

    table = features(good, facilities)
    notes = extract_notes(sample.notes(key))
    notes = notes[notes["inspection_id"].isin(good["inspection_id"])]
    result["features"] = table.to_dict("records")
    result["notes"] = notes.astype(object).where(notes.notna(), None).to_dict("records")
    published = f"{len(table)} facility rows from {len(good)} inspections, {len(notes)} notes redacted"
    result["stages"].append({"name": "publish_curated", "status": "done", "detail": published})
    audit.append(f"publish_curated: {published}, sha256 {digest(table)}")
    return finish("published", f"Analysts and models can read this month: {len(table)} facilities.")


def lineage(key: str, facility_id: str, apply_mapping: bool = False) -> list[dict[str, Any]]:
    """The received lines behind one feature row."""
    raw = sample.delivery(key)
    if apply_mapping:
        raw = raw.rename(columns={new: old for old, new in sample.RENAMES.items()})
    if schema_drift(raw)["missing"]:
        return []
    facilities = pd.read_sql_query("SELECT facility_id, active FROM facility", sample.registry())
    keep = (check_rows(raw, facilities, sample.MONTH[key]) == "") & (raw["facility_id"] == facility_id)
    return [{"line": int(i) + 2, **row} for i, row in zip(raw[keep].index, raw[keep].to_dict("records"), strict=True)]
