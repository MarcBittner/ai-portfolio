"""No-show risk model and the reminder-text A/B readout, both from the warehouse table."""
import json
import math
from functools import lru_cache

from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from . import pipeline

FEATURES = ["lead_days", "age", "prior_no_shows", "prior_visits", "prior_rate"]
NAMES = {"lead_days": "Booked further ahead", "age": "Older patient", "prior_no_shows": "Missed visits before",
         "prior_visits": "More past visits", "prior_rate": "Share of past visits missed"}
SQL = """
SELECT patient_key, source, appt_at, status, arm, lead_days, age, prior_no_shows, prior_visits,
  CASE WHEN prior_visits = 0 THEN 0 ELSE prior_no_shows * 1.0 / prior_visits END AS prior_rate
FROM fact_appointment ORDER BY appt_at, patient_key
"""


def model(data: list[dict]) -> dict:
    done = [r for r in data if r["status"] in ("attended", "no_show")]
    cut = int(len(done) * 0.7)
    train, test = done[:cut], done[cut:]

    def x(rs):
        return [[r[f] for f in FEATURES] for r in rs]

    y_train = [r["status"] == "no_show" for r in train]
    y_test = [r["status"] == "no_show" for r in test]
    clf = make_pipeline(StandardScaler(), LogisticRegression(max_iter=500)).fit(x(train), y_train)
    scores = clf.predict_proba(x(test))[:, 1]
    top = sorted(zip(scores, y_test), reverse=True)[: max(1, len(test) // 10)]
    upcoming = [r for r in data if r["status"] == "booked"]
    risks = clf.predict_proba(x(upcoming))[:, 1] if upcoming else []
    worst = sorted(zip(risks, upcoming), key=lambda p: -p[0])[:8]
    weights = clf[-1].coef_[0]
    return {
        "train_rows": len(train), "test_rows": len(test),
        "auc": round(float(roc_auc_score(y_test, scores)), 3),
        "baseline_auc": round(float(roc_auc_score(y_test, [r["prior_rate"] for r in test])), 3),
        "base_rate_pct": round(100 * sum(y_test) / len(test), 1),
        "top_decile_pct": round(100 * sum(t for _, t in top) / len(top), 1),
        "weights": sorted(({"feature": NAMES[f], "weight": round(float(w), 2)} for f, w in zip(FEATURES, weights)),
                          key=lambda d: -abs(d["weight"])),
        "call_list": [{"patient": r["patient_key"], "clinic": r["source"],
                       "when": r["appt_at"].strftime("%a %d %b %H:%M"), "lead_days": r["lead_days"],
                       "missed_before": r["prior_no_shows"], "risk_pct": round(100 * float(p))} for p, r in worst],
    }


def ab_test(data: list[dict]) -> dict:
    """Two-proportion z-test on no-show rate, with a sample-ratio check on the patient split."""
    done = [r for r in data if r["status"] in ("attended", "no_show")]
    arms = {}
    for name in ("one_way", "two_way"):
        rs = [r for r in done if r["arm"] == name]
        arms[name] = {"slots": len(rs), "no_shows": sum(r["status"] == "no_show" for r in rs),
                      "patients": len({r["patient_key"] for r in rs})}
    a, b = arms["one_way"], arms["two_way"]
    pa, pb = a["no_shows"] / a["slots"], b["no_shows"] / b["slots"]
    pooled = (a["no_shows"] + b["no_shows"]) / (a["slots"] + b["slots"])
    z = (pb - pa) / math.sqrt(pooled * (1 - pooled) * (1 / a["slots"] + 1 / b["slots"]))
    half = 1.96 * math.sqrt(pa * (1 - pa) / a["slots"] + pb * (1 - pb) / b["slots"])
    total = a["patients"] + b["patients"]
    srm_z = (a["patients"] - total / 2) / math.sqrt(total / 4)
    for arm, p in ((a, pa), (b, pb)):
        arm["no_show_pct"] = round(100 * p, 1)
    return {"one_way": a, "two_way": b, "diff_points": round(100 * (pb - pa), 1),
            "ci_low": round(100 * (pb - pa - half), 1), "ci_high": round(100 * (pb - pa + half), 1),
            "p_value": float(f"{math.erfc(abs(z) / math.sqrt(2)):.2g}"),
            "split_p_value": round(math.erfc(abs(srm_z) / math.sqrt(2)), 3)}


@lru_cache(maxsize=4)
def _insights(late: bool, mapping: tuple) -> str:
    con = pipeline.build(late, dict(mapping) or None)
    try:
        data = pipeline.rows(con, SQL)
    finally:
        con.close()
    return json.dumps({"model": model(data), "ab": ab_test(data)})


def insights(late: bool = False, mapping: dict[str, str] | None = None) -> dict:
    return json.loads(_insights(late, tuple(sorted((mapping or {}).items()))))
