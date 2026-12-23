"""One day of scoring API traffic, the detector that reads it, and the key revocation that contains it."""

from datetime import UTC, datetime

import numpy as np

from .attacks import QUERY_LIMIT
from .data import FIELDS, HIGH, LOW, patients

# A key is odd when its inputs sit this many population standard deviations from real patients.
DRIFT_LIMIT = 0.75


def traffic() -> dict:
    rng = np.random.default_rng(21)
    return {
        "care-team-app": patients(62, seed=400)[0],
        "intake-portal": patients(88, seed=401)[0],
        "vendor-sandbox": np.round(LOW + rng.random((5000, len(FIELDS))) * (HIGH - LOW), 1),
    }


def detect() -> list[dict]:
    ref = patients(6000, seed=300)[0]
    rows = []
    for key, x in traffic().items():
        drift = float(np.abs((x.mean(axis=0) - ref.mean(axis=0)) / ref.std(axis=0)).mean())
        reasons = []
        if len(x) > QUERY_LIMIT:
            reasons.append(f"{len(x)} scores in a day, limit {QUERY_LIMIT}")
        if drift > DRIFT_LIMIT:
            reasons.append(f"inputs do not look like real patients (drift {drift:.1f})")
        rows.append({"key": key, "calls": len(x), "drift": drift, "reasons": reasons, "alert": bool(reasons)})
    return rows


def record(row: dict, when: datetime | None = None) -> str:
    when = when or datetime.now(UTC)
    return "\n".join([
        f"Incident: suspected model copying through API key {row['key']}",
        f"Severity: high. Contained {when:%Y-%m-%d %H:%M} UTC by revoking the key.",
        "Detected by: " + "; ".join(row["reasons"]) + ".",
        "Impact: the scores returned to this key must be treated as copied. No patient records were sent out.",
        "Next: find the key owner; issue a new key with the daily limit and band-only answers;",
        "check other keys for the same input pattern; review the release gate results.",
    ])
