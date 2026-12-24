"""The invented pilot: a detector trained on past repairs, scored on motors it has not seen."""
from functools import lru_cache
from math import sqrt
from statistics import median

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from . import signals

WEEKS = 16
HISTORY_MOTORS = 20
PILOT_MOTORS = 24
# pilot motor number: (defect, week it starts, week the motor was pulled)
DEFECTS = {2: ("outer", 4, 14), 5: ("inner", 6, 16), 9: ("outer", 2, 11), 12: ("inner", 8, 16),
           15: ("outer", 9, 16), 19: ("inner", 3, 12), 22: ("outer", 11, 16)}
LOOSE = {4: 0.9, 11: 0.7, 17: 1.1}
# A healthy motor bolted beside a compressor that knocks close to the outer race frequency.
NEIGHBOUR = 20
# One defect stays faint against a noisy mount.
FAINT = {15: 0.22}
ISSUES = {(7, w): "clipped" for w in (5, 6, 7)} | {(14, 9): "dropout", (14, 10): "dropout", (21, 3): "dropout"} | {
    (2, 8): "dropout", (16, 12): "clipped"}
TODAY_RISE = 1.35


def motor_id(n: int) -> str:
    return f"TM-{100 + n}"


def severity(defect: tuple | None, week: int, strength: float) -> float:
    if not defect or week < defect[1]:
        return 0.0
    _, start, pulled = defect
    return strength * (0.12 + 0.88 * ((week - start) / max(1, pulled - 1 - start)) ** 1.3)


def pilot_signal(n: int, week: int) -> np.ndarray:
    defect = DEFECTS.get(n)
    rng = np.random.default_rng((11, n))
    noise, strength = rng.uniform(0.14, 0.3), rng.uniform(0.75, 1.15)
    s = severity(defect, week, FAINT.get(n, strength))
    looseness = LOOSE.get(n, 0.0) * max(0, week - 6) / 8 + max(0.0, s - 0.3) * (0.9 if n % 3 == 0 or n < 6 else 0.1)
    kind = defect[0] if defect else ""
    if n == NEIGHBOUR and week >= 10:
        kind, s = "outer", 0.3
    return signals.snapshot((2, n, week), kind, s, noise, looseness, ISSUES.get((n, week), ""))


def history_signal(n: int, week: int) -> tuple[np.ndarray, int]:
    rng = np.random.default_rng((7, n))
    defect = (("outer", "inner")[n % 2], int(rng.integers(3, 9)), WEEKS) if n < HISTORY_MOTORS // 2 else None
    s = severity(defect, week, rng.uniform(0.75, 1.15))
    looseness = 0.8 * week / WEEKS if n % 7 == 3 else 0.0
    x = signals.snapshot((1, n, week), defect[0] if defect else "", s, rng.uniform(0.14, 0.3), looseness)
    return x, int(s > 0)


@lru_cache(maxsize=1)
def scored() -> dict:
    rows, labels = [], []
    for n in range(HISTORY_MOTORS):
        for week in range(1, WEEKS + 1):
            x, label = history_signal(n, week)
            rows.append(signals.features(x))
            labels.append(label)
    model = make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000)).fit(rows, labels)
    motors = []
    for n in range(1, PILOT_MOTORS + 1):
        weeks = []
        for week in range(1, WEEKS + 1):
            x = pilot_signal(n, week)
            problem = signals.data_problem(x)
            p = None if problem else float(model.predict_proba([signals.features(x)])[0, 1])
            weeks.append({"week": week, "score": p, "rms": None if problem else signals.rms(x), "problem": problem})
        motors.append({"n": n, "weeks": weeks})
    coef = model.named_steps["logisticregression"].coef_[0]
    return {"motors": motors, "training_snapshots": len(rows), "training_positives": sum(labels),
            "weights": dict(zip(signals.FEATURES, (round(float(c), 2) for c in coef)))}


def first_alert(flags: list[tuple[int, bool]]) -> int | None:
    """Two flagged usable readings in a row raise the alert; unusable weeks are skipped."""
    previous = False
    for week, flagged in flags:
        if flagged and previous:
            return week
        previous = flagged
    return None


def wilson(hits: int, n: int) -> tuple[int, int]:
    if not n:
        return 0, 100
    z, p = 1.96, hits / n
    d = 1 + z * z / n
    mid = (p + z * z / (2 * n)) / d
    half = z * sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return round(max(0.0, mid - half) * 100), round(min(1.0, mid + half) * 100)


def judge(alerts: dict[int, int | None]) -> dict:
    caught, leads, false_alarms = [], [], []
    for n, week in alerts.items():
        defect = DEFECTS.get(n)
        if week is None:
            continue
        if not defect or week < defect[1]:
            false_alarms.append(motor_id(n))
        elif week < defect[2]:
            caught.append(motor_id(n))
            leads.append(defect[2] - week)
    return {"caught": caught, "defects": len(DEFECTS), "interval": wilson(len(caught), len(DEFECTS)),
            "lead_weeks": float(median(leads)) if leads else 0.0, "false_alarms": false_alarms}


def results(threshold: float) -> dict:
    data = scored()
    detector, today, motors = {}, {}, []
    for m in data["motors"]:
        n, weeks = m["n"], m["weeks"]
        usable = [w for w in weeks if not w["problem"]]
        base = median(w["rms"] for w in usable[:4])
        detector[n] = first_alert([(w["week"], w["score"] >= threshold) for w in usable])
        today[n] = first_alert([(w["week"], w["rms"] >= base * TODAY_RISE) for w in usable])
        defect = DEFECTS.get(n)
        motors.append({"id": motor_id(n), "n": n, "alert_week": detector[n], "today_week": today[n],
                       "defect": defect[0] if defect else "", "pulled_week": defect[2] if defect else None,
                       "weeks": [{"week": w["week"], "problem": w["problem"],
                                  "score": None if w["score"] is None else round(w["score"], 2)} for w in weeks]})
    total = PILOT_MOTORS * WEEKS
    bad = sum(1 for m in data["motors"] for w in m["weeks"] if w["problem"])
    return {"threshold": threshold, "weeks": WEEKS, "motors": motors, "detector": judge(detector),
            "today": judge(today), "readings": total, "unusable": bad,
            "usable_pct": round(100 * (total - bad) / total, 1),
            "training_snapshots": data["training_snapshots"], "weights": data["weights"]}
