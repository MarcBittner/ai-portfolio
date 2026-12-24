"""Retrain in three ways, score each on cases it did not see, and say which one may replace the live model."""
import numpy as np
from scipy.optimize import minimize

from .monitor import calibration_shift, known_by, logit, ratio_line, review, shares, sigmoid

FOLDS = 4
RECIPES = [
    ("live", "Keep the live model"),
    ("shift", "Live model, level corrected"),
    ("newest", "Retrain on the newest labels as they stand"),
    ("finished", "Retrain on finished cases only"),
    ("corrected", "Retrain on the newest cases, corrected for late filing"),
]


def loss(y, risk, share):
    """Log loss per case of what can be seen by now: an outcome shows with chance risk * share."""
    show = np.clip(risk * share, 1e-9, 1 - 1e-9)
    return -np.where(np.asarray(y) > 0, np.log(show), np.log(1 - show))


def fit(base, z, y, share, spread=0.5):
    """Logistic regression that starts from the live model (base, in log-odds) and learns only what changed.

    The penalty is a normal prior around "no change", so a short period cannot throw the live model away.
    """
    design = np.column_stack([np.ones(len(base)), z])
    prior = np.r_[2.0, np.full(z.shape[1], spread)]
    y = np.asarray(y) > 0

    def objective(d):
        risk = sigmoid(base + design @ d)
        show = np.clip(risk * share, 1e-12, 1 - 1e-12)
        slope = np.where(y, 1 - risk, -show * (1 - risk) / (1 - show))
        value = -np.sum(np.where(y, np.log(show), np.log(1 - show))) + 0.5 * np.sum((d / prior) ** 2)
        return value, -design.T @ slope + d / prior**2

    return minimize(objective, np.zeros(design.shape[1]), jac=True, method="L-BFGS-B").x


def design(log, reference):
    """Features on a common scale, one column per segment, and the live score itself."""
    centre, scale = reference.x.mean(axis=0), reference.x.std(axis=0)
    base = logit(reference.score)
    parts = [(log.x - centre) / np.where(scale > 0, scale, 1),
             np.column_stack([log.segment == i for i in range(len(log.names))]).astype(float) * 2,
             ((logit(log.score) - base.mean()) / (base.std() or 1))[:, None]]
    return np.column_stack(parts)


def training_rows(log, s, recipe):
    known = known_by(log, s.as_of) >= 0
    if recipe == "finished":
        last = min(s.window_end, s.as_of - s.window)
        mask = (log.day <= last) & (log.day > last - 7 * s.weeks)
    else:
        mask = (log.day >= s.window_start) & (log.day <= s.window_end)
    return mask, known


def predictor(log, s, share, recipe, keep):
    """Train on the rows of `keep` that the recipe may use; returns a function from cases to risk."""
    if recipe == "live":
        return lambda rows: rows.score
    mask, known = training_rows(log, s, recipe)
    train, y = log.rows(mask & keep), known[mask & keep]
    if not len(train.day):
        raise ValueError("No cases to train on in this period.")
    f = share[np.clip(s.as_of - train.day, 0, s.window)]
    if recipe == "shift":
        d = calibration_shift(y, train.score, f)
        return lambda rows: sigmoid(logit(rows.score) + d)
    if recipe in ("newest", "finished"):
        f = np.ones(len(f))
    weights = fit(logit(train.score), design(train, train), y, f)
    return lambda rows: sigmoid(logit(rows.score) + weights[0] + design(rows, train) @ weights[1:])


def compare(log, s):
    r = review(log, s)
    share, var = shares(log, s)
    period = (log.day >= s.window_start) & (log.day <= s.window_end) & (log.day <= s.as_of)
    cur = log.rows(period)
    age = np.minimum(s.as_of - cur.day, s.window)
    f, v, y = share[age], var[age], known_by(cur, s.as_of) >= 0
    fold = np.random.default_rng(0).integers(0, FOLDS, len(log.day))

    rows, per_case = [], {}
    for recipe, name in RECIPES:
        risk = np.empty(len(cur.day))
        for k in range(FOLDS):
            risk[fold[period] == k] = predictor(log, s, share, recipe, fold != k)(cur.rows(fold[period] == k))
        risk = np.clip(risk, 1e-6, 1 - 1e-6)
        per_case[recipe] = loss(y, risk, f)
        groups = [{"name": n, **ratio_line(*(a[cur.segment == i] for a in (y, risk, f, v)))}
                  for i, n in enumerate(log.names) if np.any(cur.segment == i)]
        limit = np.log(1 + s.tolerance)
        z = 2.4 if len(groups) > 1 else 1.96  # stricter per group, because several groups are looked at
        fails = [g["name"] for g in groups
                 if abs(g["log_ratio"]) > limit and abs(g["log_ratio"]) > z * g["se"]]
        gain = per_case["live"] - per_case[recipe]
        se = float(np.std(gain) / len(gain) ** 0.5)
        rows.append({"id": recipe, "name": name, "loss_plain": float(loss(y, risk, np.ones(len(f))).mean()),
                     "loss_corrected": float(per_case[recipe].mean()), "fails": fails,
                     "gain_z": float(gain.mean() / se) if se > 0 else 0.0,
                     "groups": [{"name": g["name"], "ratio": g["ratio"], "low": g["low"], "high": g["high"]}
                                for g in groups]})
    if r["verdict"]["action"] == "wait":
        speed = "The filing speed is in doubt" if r["speed"]["changed"] and not r["finished_only"] else "There are too few outcomes"
        return {"rows": rows, "pick": None, "folds": FOLDS,
                "note": f"{speed}, so none of these scores can be trusted today and nothing is released."}
    good = [x for x in rows if x["id"] != "live" and not x["fails"] and x["gain_z"] > 1.64]
    if not good or r["verdict"]["action"] == "hold":
        note = ("The check above found no error that needs a new model." if r["verdict"]["action"] == "hold" else
                "No candidate beats the live model by more than luck allows. The live model stays.")
        return {"rows": rows, "pick": "live", "folds": FOLDS, "note": note}
    best = min(good, key=lambda x: x["loss_corrected"])
    simple = next((x for x in good if x["id"] == "shift"), None)
    if simple and best is not simple:
        extra = per_case["shift"] - per_case[best["id"]]
        if extra.mean() < 1.64 * np.std(extra) / len(extra) ** 0.5:
            return {"rows": rows, "pick": "shift", "folds": FOLDS,
                    "note": "A retrain does not beat the one-number correction by more than luck allows, "
                            "so the simpler change wins."}
    return {"rows": rows, "pick": best["id"], "folds": FOLDS,
            "note": "Lowest corrected error, and no segment outside your limit."}


def outcome(risk, happened, check_cost, miss_cost):
    checked = risk > check_cost / miss_cost
    missed = int(np.count_nonzero(happened & ~checked))
    n = int(np.count_nonzero(checked))
    return {"predicted": float(risk.sum()), "checked": n, "missed": missed,
            "cost": float(n * check_cost + missed * miss_cost)}


def replay(log, s, check_cost, miss_cost, weeks=4):
    """Score the next weeks with each candidate as trained today, and settle it with the finished outcomes."""
    start, end = s.as_of + 1, s.as_of + 7 * weeks
    ahead = log.rows((log.day >= start) & (log.day <= end))
    if not len(ahead.day) or int(log.day.max()) < end or log.finished_through < end + s.window:
        raise ValueError(f"This file has no finished outcomes for the {weeks} weeks after today. "
                         "Choose an earlier date as today.")
    share, _ = shares(log, s)
    happened = ahead.delay >= 0
    everyone = np.ones(len(log.day), dtype=bool)
    rows = []
    for recipe, name in RECIPES:
        risk = predictor(log, s, share, recipe, everyone)(ahead)
        by_segment = [{"name": n, "predicted": float(risk[ahead.segment == i].sum()),
                       "actual": int(happened[ahead.segment == i].sum())} for i, n in enumerate(log.names)]
        rows.append({"id": recipe, "name": name, "segments": by_segment,
                     **outcome(risk, happened, check_cost, miss_cost)})
    return {"check_above": check_cost / miss_cost, "start": start, "end": end, "final_on": end + s.window, "cases": len(ahead.day),
            "actual": int(happened.sum()), "rows": rows}
