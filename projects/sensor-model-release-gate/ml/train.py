"""Makes up a leak-test data set, trains the candidate models and writes what C# serves."""

import argparse
import hashlib
import json
import pathlib

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

SEED = 20261229
SITES = {  # outgassing size, chamber temperature
    "Plant North": (0.5, 21.0),
    "Plant Coast": (1.6, 27.0),
    "Plant Old Line": (0.9, 23.0),
}
T = np.arange(1, 41) * 0.5
RULE_LIMIT = 0.11
SHAPE = ["early_slope", "late_slope"]
WITH_TEMP = SHAPE + ["chamber_temp"]


def parts(rng, per_site):
    rows = []
    for site, (wet, temp) in SITES.items():
        for i in range(per_site):
            leak = bool(rng.random() < 0.18)
            chamber_temp = float(temp + rng.normal(0, 1.5))
            gas = wet * rng.uniform(0.2, 1.8) * (1 + 0.04 * (chamber_temp - 23))
            rate = rng.uniform(0.025, 0.30) if leak else 0.0
            trace = rate * T + gas * (1 - np.exp(-T / 3.0)) + rng.normal(0, 0.07, T.size)
            trace = np.round(trace, 4)
            rows.append({"id": f"{site.split()[-1][0]}-{i + 1:04d}", "site": site, "leak": leak,
                         "chamber_temp": round(chamber_temp, 2), "trace": trace.tolist()})
    return rows


def features(row):
    y = np.array(row["trace"])
    return {
        "early_slope": float(np.polyfit(T[:10], y[:10], 1)[0]),
        "late_slope": float(np.polyfit(T[-14:], y[-14:], 1)[0]),
        "total_slope": float(y[-1] / T[-1]),
        "chamber_temp": row["chamber_temp"],
    }


def fit(rows, names):
    x = np.array([[features(r)[n] for n in names] for r in rows])
    y = np.array([r["leak"] for r in rows])
    scaler = StandardScaler().fit(x)
    model = LogisticRegression(C=10.0, max_iter=1000).fit(scaler.transform(x), y)
    return scaler, model


def export(scaler, model, names):
    return {"features": names, "mean": scaler.mean_.tolist(), "scale": scaler.scale_.tolist(),
            "weights": model.coef_[0].tolist(), "bias": float(model.intercept_[0])}


def scores(scaler, model, names, rows):
    x = np.array([[features(r)[n] for n in names] for r in rows])
    return model.predict_proba(scaler.transform(x))[:, 1].tolist()


def build():
    rng = np.random.default_rng(SEED)
    train, holdout = parts(rng, 700), parts(rng, 300)
    for r in holdout:
        r["features"] = features(r)
    models = []
    for key, name, names in (("shape", "Curve shape", SHAPE), ("temp", "Curve shape and temperature", WITH_TEMP)):
        scaler, model = fit(train, names)
        again = export(*fit(train, names), names)
        spec = export(scaler, model, names)
        spec.update(key=key, name=name, repeatable=again == spec, python=scores(scaler, model, names, holdout))
        models.append(spec)
    # The classic hand port: the weights cross over, the scaling step does not.
    ported = dict(models[0], key="ported", name="Curve shape, hand-ported")
    ported["mean"] = [0.0] * len(SHAPE)
    ported["scale"] = [1.0] * len(SHAPE)
    models.append(ported)
    return holdout, models


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="artifacts")
    out = pathlib.Path(ap.parse_args().out)
    out.mkdir(parents=True, exist_ok=True)
    holdout, models = build()
    data = json.dumps(holdout, separators=(",", ":")).encode()
    (out / "holdout.json").write_bytes(data)
    (out / "models.json").write_text(json.dumps({
        "seed": SEED, "data_sha256": hashlib.sha256(data).hexdigest(),
        "rule_limit": RULE_LIMIT, "models": models}))


if __name__ == "__main__":
    main()
