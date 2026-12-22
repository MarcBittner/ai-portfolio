"""Train champion and challengers, validate out of time, and write artifacts/."""

import json
import pickle
import sqlite3
from pathlib import Path

import lightgbm as lgb
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from . import data, metrics

ARTIFACTS = Path(__file__).resolve().parent / "artifacts"
CHAMPION_FEATURES = ["bureau_score", "thin_file", "dti", "revolving_util", "inquiries_6m"]
CANDIDATES = {
    "champion": {"label": "Champion: logistic scorecard on bureau data", "features": CHAMPION_FEATURES},
    "challenger_cashflow": {"label": "Challenger A: LightGBM with cash-flow features, monotone", "features": data.FEATURES},
    "challenger_zip": {"label": "Challenger B: A plus a ZIP income index", "features": [*data.FEATURES, "zip_income_index"]},
}
TARGET_BAD_RATE = 0.06
LOSS_GIVEN_DEFAULT = 0.82


def matrix(d: dict, features: list[str]) -> np.ndarray:
    return np.column_stack([d[f] for f in features]).astype(float)


def fill(x: np.ndarray, features: list[str]) -> np.ndarray:
    if "bureau_score" in features:
        x = x.copy()
        i = features.index("bureau_score")
        x[np.isnan(x[:, i]), i] = 650.0
    return x


def log_odds(p: np.ndarray) -> np.ndarray:
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p)).reshape(-1, 1)


def train(d: dict) -> dict:
    y, month = d["default_12m"], d["month"]
    tr, va = month < data.TRAIN_END, (month >= data.TRAIN_END) & (month < data.VALID_END)
    models = {}
    for name, spec in CANDIDATES.items():
        feats = spec["features"]
        x = matrix(d, feats)
        if name == "champion":
            model = make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000))
            model.fit(fill(x, feats)[tr], y[tr])
            raw = model.predict_proba(fill(x, feats))[:, 1]
        else:
            model = lgb.train({"objective": "binary", "learning_rate": 0.03, "num_leaves": 15, "min_data_in_leaf": 300, "feature_fraction": 0.9,
                               "monotone_constraints": [data.MONOTONE.get(f, 0) for f in feats], "seed": 7, "num_threads": 1, "verbosity": -1},
                              lgb.Dataset(x[tr], y[tr], feature_name=feats), num_boost_round=260)
            raw = model.predict(x)
        platt = LogisticRegression(C=1e6).fit(log_odds(raw[va]), y[va])
        models[name] = {"model": model, "platt": platt, "features": feats, "pd": platt.predict_proba(log_odds(raw))[:, 1]}
    return models


def vintage_report(d: dict) -> tuple[str, list[dict]]:
    sql = (Path(__file__).parent / "vintage.sql").read_text()
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    db.execute("CREATE TABLE loans (vintage TEXT, loan_amount REAL, default_12m INTEGER, chargeoff_amount REAL, thin_file INTEGER)")
    db.executemany("INSERT INTO loans VALUES (?,?,?,?,?)",
                   [(data.MONTHS[m], float(a), int(b), float(a) * LOSS_GIVEN_DEFAULT * int(b), int(t))
                    for m, a, b, t in zip(d["month"], d["loan_amount"], d["default_12m"], d["thin_file"], strict=True)])
    return sql, [dict(r) for r in db.execute(sql)]


def report(d: dict, models: dict) -> dict:
    y, month, group = d["default_12m"], d["month"], d["group"]
    oot, tr = month >= data.VALID_END, month < data.TRAIN_END
    champ = models["champion"]
    champ_cut = metrics.cutoff_for_bad_rate(champ["pd"][oot], TARGET_BAD_RATE)
    champ_ok = champ["pd"][oot] <= champ_cut
    out = {}
    for name, m in models.items():
        p = m["pd"][oot]
        cut = metrics.cutoff_for_bad_rate(p, TARGET_BAD_RATE)
        ok = p <= cut
        table = metrics.calibration(y[oot], p)
        swap_in, swap_out = ok & ~champ_ok, ~ok & champ_ok
        out[name] = {
            "label": CANDIDATES[name]["label"], "features": m["features"], **metrics.discrimination(y[oot], p),
            "calibration": table, "calibration_error_pts": metrics.calibration_error(table),
            "cutoff": cut, "cutoff_pd_pct": round(100 * cut, 2), "approval_rate_pct": round(100 * float(ok.mean()), 1),
            "approved_bad_rate_pct": round(100 * float(y[oot][ok].mean()), 2),
            "thin_file_approval_pct": round(100 * float(ok[d["thin_file"][oot] == 1].mean()), 1),
            "adverse_impact_ratio": metrics.adverse_impact_ratio(ok, group[oot]),
            "swap_in": {"loans": int(swap_in.sum()), "bad_rate_pct": round(100 * float(y[oot][swap_in].mean()), 2) if swap_in.any() else None},
            "swap_out": {"loans": int(swap_out.sum()), "bad_rate_pct": round(100 * float(y[oot][swap_out].mean()), 2) if swap_out.any() else None},
            "score_psi": metrics.psi(m["pd"][tr], p),
        }
    drift = sorted(({"feature": f, "psi": metrics.psi(d[f][tr].astype(float), d[f][oot].astype(float))} for f in data.FEATURES), key=lambda r: -r["psi"])
    sql, vintages = vintage_report(d)
    splits = {"train": [data.MONTHS[0], data.MONTHS[data.TRAIN_END - 1]], "calibration": [data.MONTHS[data.TRAIN_END], data.MONTHS[data.VALID_END - 1]],
              "out_of_time": [data.MONTHS[data.VALID_END], data.MONTHS[-1]], "out_of_time_loans": int(oot.sum())}
    return {"loans": len(y), "splits": splits,
            "target_bad_rate_pct": 100 * TARGET_BAD_RATE, "models": out, "drift": drift, "vintage_sql": sql, "vintages": vintages}


def main() -> None:
    d = data.generate()
    models = train(d)
    ARTIFACTS.mkdir(exist_ok=True)
    (ARTIFACTS / "report.json").write_text(json.dumps(report(d, models)))
    with (ARTIFACTS / "models.pkl").open("wb") as f:
        pickle.dump({n: {k: m[k] for k in ("model", "platt", "features")} for n, m in models.items()}, f)


if __name__ == "__main__":
    main()
