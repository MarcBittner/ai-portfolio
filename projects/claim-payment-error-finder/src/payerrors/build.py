"""`python -m payerrors.build` writes the claims database, the trained model and the answers for the held batch."""

from __future__ import annotations

import json
import os
import sqlite3
from pathlib import Path

import joblib
import numpy as np

from .data import BATCH, CODES, FIRMS, generate, recoveries
from .model import build_features, train


def data_dir() -> Path:
    return Path(os.environ.get("DATA_DIR") or Path(__file__).resolve().parents[2] / ".data")


def build(out: Path, per_month: int = 3200) -> None:
    out.mkdir(parents=True, exist_ok=True)
    rows, errors = generate(per_month)
    month_of = {r["claim_id"]: r["month"] for r in rows}
    found = recoveries(errors, month_of)
    db = out / "claims.db"
    db.unlink(missing_ok=True)
    con = sqlite3.connect(db)
    con.executescript("""
        CREATE TABLE codes (proc_code TEXT PRIMARY KEY, description TEXT, usual_units INT, max_units INT);
        CREATE TABLE claims (claim_id TEXT PRIMARY KEY, month INT, member_id TEXT, provider_id TEXT, proc_code TEXT,
                             modifier TEXT, service_date TEXT, units INT, contract_rate REAL, paid REAL);
        CREATE TABLE audit (claim_id TEXT PRIMARY KEY, error_type TEXT, overpaid REAL, recovered_by TEXT, fee REAL);
        CREATE INDEX claims_visit ON claims (member_id, provider_id, service_date, proc_code);
    """)
    con.executemany("INSERT INTO codes VALUES (?,?,?,?)", [(c, v[0], v[2], v[3]) for c, v in CODES.items()])
    con.executemany("""INSERT INTO claims VALUES (:claim_id,:month,:member_id,:provider_id,:proc_code,
                       :modifier,:service_date,:units,:contract_rate,:paid)""", rows)
    # The held batch has not been paid or audited, so its answers stay outside the database.
    con.executemany("INSERT INTO audit VALUES (?,?,?,?,?)", [
        (i, e["kind"], e["over"], found.get(i), round(e["over"] * FIRMS[found[i]], 2) if i in found else 0.0)
        for i, e in errors.items() if month_of[i] < BATCH])
    con.commit()
    ids, x = build_features(con)
    con.close()
    months = np.array([month_of[i] for i in ids])
    labels = np.array([i in errors for i in ids])
    model = train(x, months, labels)
    joblib.dump({"model": model, "ids": ids, "x": x, "scores": model.predict_proba(x)[:, 1]}, out / "model.joblib", compress=3)
    (out / "answers.json").write_text(json.dumps({i: e for i, e in errors.items() if month_of[i] == BATCH}))


if __name__ == "__main__":
    build(data_dir())
