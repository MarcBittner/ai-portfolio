"""Four-week acute-event risk. Data sources are added one at a time and each must pass the gate."""

import numpy as np
from sklearn.cluster import KMeans
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .data import DIAGNOSES

SOURCES = {
    "clinician scales and history": ["score_ratio", "weeks_since_score", "failed_trials", "prior_events", *DIAGNOSES],
    "wearables": ["sleep_change", "irregularity", "steps_ratio", "wear_fraction"],
    "voice": ["speech_ratio", "pause_change"],
}
LABELS = {
    "score_ratio": "symptom score against own baseline", "weeks_since_score": "weeks since last clinician score",
    "failed_trials": "failed medication trials", "prior_events": "earlier acute events",
    "sleep_change": "sleep hours against own usual", "irregularity": "irregular sleep timing",
    "steps_ratio": "activity against own usual", "wear_fraction": "days the device was worn",
    "speech_ratio": "speech rate against own usual", "pause_change": "pausing against own usual",
}
GATE_SEED = 11


def matrix(rows, cols):
    def value(r, c):
        if c in DIAGNOSES:
            return float(r["diagnosis"] == c)
        v = r[c]
        return np.nan if v is None else float(v)

    return np.array([[value(r, c) for c in cols] for r in rows])


def fit_logistic(x, y):
    return make_pipeline(
        SimpleImputer(strategy="median", add_indicator=True), StandardScaler(), LogisticRegression(max_iter=2000)
    ).fit(x, y)


def usable(rows):
    return [r for r in rows if 3 <= r["week"] <= 21 and r["baseline"] is not None]


def split(rows, seed=GATE_SEED):
    ids = np.array(sorted({r["patient_id"] for r in rows}))
    np.random.default_rng(seed).shuffle(ids)
    test_ids = set(ids[: int(0.35 * len(ids))].tolist())
    return [r for r in rows if r["patient_id"] not in test_ids], [r for r in rows if r["patient_id"] in test_ids]


def labels(rows):
    return np.array([r["event_next_4w"] for r in rows])


def bootstrap_gain(test, y, new, old, n=300, seed=5):
    """AUC difference, resampling whole patients because their weeks are not independent."""
    groups = {}
    for i, r in enumerate(test):
        groups.setdefault(r["patient_id"], []).append(i)
    groups = [np.array(v) for v in groups.values()]
    rng = np.random.default_rng(seed)
    diffs = []
    for _ in range(n):
        i = np.concatenate([groups[k] for k in rng.integers(0, len(groups), len(groups))])
        diffs.append(roc_auc_score(y[i], new[i]) - roc_auc_score(y[i], old[i]))
    return tuple(float(v) for v in np.percentile(diffs, [2.5, 97.5]))


def train(rows):
    train_rows, test = split(usable(rows))
    y_train, y = labels(train_rows), labels(test)
    cols, shipped_cols, shipped, shipped_p, ladder = [], [], None, None, []
    for source, added in SOURCES.items():
        cols = shipped_cols + added
        model = fit_logistic(matrix(train_rows, cols), y_train)
        p = model.predict_proba(matrix(test, cols))[:, 1]
        step = {"source": source, "auc": float(roc_auc_score(y, p)), "brier": float(brier_score_loss(y, p))}
        if shipped is None:
            step.update(gain=None, low=None, high=None, ships=True)
            base = (model, cols, p)
        else:
            low, high = bootstrap_gain(test, y, p, shipped_p)
            step.update(gain=step["auc"] - float(roc_auc_score(y, shipped_p)), low=low, high=high, ships=low > 0.005)
        ladder.append(step)
        if step["ships"]:
            shipped, shipped_cols, shipped_p = model, cols, p
    boosted = HistGradientBoostingClassifier(max_depth=3, learning_rate=0.05, max_iter=150, random_state=0)
    boosted.fit(matrix(train_rows, shipped_cols), y_train)
    order = np.argsort(shipped_p)[::-1]
    flagged = order[: max(1, len(order) // 20)]
    bins = [{"predicted": float(shipped_p[i].mean()), "observed": float(y[i].mean()), "n": len(i)}
            for i in np.array_split(np.argsort(shipped_p), 8)]
    subgroups = []
    for dx in DIAGNOSES:
        m = np.array([r["diagnosis"] == dx for r in test])
        subgroups.append({"diagnosis": dx, "patient_weeks": int(m.sum()), "event_rate": float(y[m].mean()),
                          "auc": float(roc_auc_score(y[m], shipped_p[m]))})
    return {
        "ladder": ladder, "model": shipped, "cols": shipped_cols, "base_model": base[0], "base_cols": base[1],
        "train": train_rows, "test": test,
        "evaluation": {
            "patient_weeks_train": len(train_rows), "patient_weeks_test": len(test), "event_rate": float(y.mean()),
            "boosted_auc": float(roc_auc_score(y, boosted.predict_proba(matrix(test, shipped_cols))[:, 1])),
            "flag_share": 0.05, "flag_cut": float(shipped_p[flagged].min()),
            "precision": float(y[flagged].mean()), "recall": float(y[flagged].sum() / y.sum()),
            "calibration": bins, "subgroups": subgroups,
        },
    }


def reasons(model, cols, x, top=3):
    imputer, scaler, clf = model[0], model[1], model[2]
    z = scaler.transform(imputer.transform(x.reshape(1, -1)))[0]
    contrib = (clf.coef_[0] * z)[: len(cols)]
    ranked = [i for i in np.argsort(contrib)[::-1] if contrib[i] > 0.05 and cols[i] not in DIAGNOSES]
    return [LABELS[cols[i]] for i in ranked[:top]]


def psi(reference, current, bins=10):
    reference, current = reference[~np.isnan(reference)], current[~np.isnan(current)]
    edges = np.unique(np.quantile(reference, np.linspace(0, 1, bins + 1)))[1:-1]
    a = np.bincount(np.searchsorted(edges, reference), minlength=len(edges) + 1) / len(reference)
    b = np.bincount(np.searchsorted(edges, current), minlength=len(edges) + 1) / len(current)
    a, b = np.clip(a, 1e-4, None), np.clip(b, 1e-4, None)
    return float(((b - a) * np.log(b / a)).sum())


def device_change(fitted):
    """A firmware update under-counts steps and sleep. Detect it, then fall back to the model without the device."""
    test, model, cols = fitted["test"], fitted["model"], fitted["cols"]
    y = labels(test)
    changed = [dict(r) for r in test]
    for r in changed:
        if r["sleep_change"] is not None:
            r["sleep_change"] -= 1.1
        if r["steps_ratio"] is not None:
            r["steps_ratio"] *= 0.65
    device = [c for c in cols if c in SOURCES["wearables"]]
    ref, x = matrix(fitted["train"], cols), matrix(changed, cols)
    drift = [{"feature": LABELS[c], "psi": psi(ref[:, cols.index(c)], x[:, cols.index(c)])} for c in device]
    cut = fitted["evaluation"]["flag_cut"]

    def measure(p):
        return {"auc": float(roc_auc_score(y, p)), "flag_rate": float((p >= cut).mean())}

    fallback = fitted["base_model"].predict_proba(matrix(test, fitted["base_cols"]))[:, 1]
    fb = measure(fallback)
    fb["flag_rate"] = float((fallback >= np.quantile(fallback, 0.95)).mean())
    return {
        "drift": drift, "alarm": any(d["psi"] > 0.2 for d in drift),
        "before": measure(model.predict_proba(matrix(test, cols))[:, 1]),
        "after": measure(model.predict_proba(x)[:, 1]), "fallback": fb,
    }


NEXT_PROJECT = {
    "improving early": "Test whether the week-4 change is enough to confirm a plan sooner.",
    "improving late": "Study what separates slow responders from non-responders before switching at week 8.",
    "little change": "Build a non-response flag at week 8 to bring the medication review forward.",
    "relapsing": "Model relapse warning from sleep change in the weeks before the score rises.",
    "modest improvement": "Add functional outcomes; symptom scores alone may miss what changed.",
}


def phenotypes(rows, k=5):
    series = {}
    for r in rows:
        if r["week"] % 2 == 0 and r["score_ratio"] is not None:
            series.setdefault(r["patient_id"], []).append(r["score_ratio"])
    ids = sorted(series)
    x = np.array([series[i] for i in ids])
    km = KMeans(n_clusters=k, n_init=10, random_state=0).fit(x)
    out = []
    for c in range(k):
        curve = x[km.labels_ == c].mean(axis=0)
        low, end, mid = curve.min(), curve[-1], curve[4]
        if end - low > 0.18:
            name = "relapsing"
        elif end > 0.85:
            name = "little change"
        elif end > 0.58:
            name = "modest improvement"
        elif mid < 0.62:
            name = "improving early"
        else:
            name = "improving late"
        out.append({"name": name, "patients": int((km.labels_ == c).sum()), "curve": [round(float(v), 3) for v in curve],
                    "next_project": NEXT_PROJECT[name]})
    return sorted(out, key=lambda c: -c["patients"])
