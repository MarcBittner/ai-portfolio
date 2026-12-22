"""One feature definition for training and serving. Retrieval and history features are SQL."""
import numpy as np

HOLDOUT_WEEK = 40

FEATURES = ["treats_concern", "offers_time", "offers_format", "years", "therapist_stay_rate", "trauma_case", "trauma_experience"]
LABELS = {
    "treats_concern": "treats this concern",
    "offers_time": "free at the preferred time",
    "offers_format": "offers the preferred format",
    "years": "years of practice",
    "therapist_stay_rate": "past members kept coming",
    "trauma_case": "trauma case",
    "trauma_experience": "experience with trauma",
}

RETRIEVE = """
SELECT t.id FROM therapist t
WHERE EXISTS (SELECT 1 FROM therapist_tag s WHERE s.therapist_id = t.id AND s.kind = 'state' AND s.value = :state)
  AND EXISTS (SELECT 1 FROM therapist_tag l WHERE l.therapist_id = t.id AND l.kind = 'language' AND l.value = :language)
ORDER BY t.id
"""

# Stay rate uses only weeks before the cut-off, so held-out outcomes never leak into a feature.
STAY_RATE = """
SELECT therapist_id, (SUM(stayed) + 5.0) / (COUNT(*) + 10.0) AS rate FROM past_match WHERE week < ? GROUP BY therapist_id
"""


def stay_rates(db, before_week):
    return {r["therapist_id"]: r["rate"] for r in db.execute(STAY_RATE, (before_week,))}


def retrieve(db, member):
    return [r["id"] for r in db.execute(RETRIEVE, {"state": member["state"], "language": member["language"]})]


def vector(m, t, rate):
    trauma = m["concern"] == "trauma"
    return [
        float(m["concern"] in t["concern"]),
        float(m["time"] in t["time"]),
        float(m["format"] in t["format"]),
        float(t["years"]),
        rate,
        float(trauma),
        float(trauma and m["concern"] in t["concern"] and t["years"] >= 8),
    ]


def training_frame(db, therapists):
    by_id = {t["id"]: t for t in therapists}
    rates = stay_rates(db, HOLDOUT_WEEK)
    rows = db.execute("SELECT p.*, m.state, m.language, m.concern, m.format, m.time FROM past_match p JOIN member m ON m.id = p.member_id").fetchall()
    X = np.array([vector(r, by_id[r["therapist_id"]], rates.get(r["therapist_id"], 0.5)) for r in rows])
    y = np.array([r["stayed"] for r in rows])
    held = np.array([r["week"] >= HOLDOUT_WEEK for r in rows])
    sessions = np.array([[r["sessions"]] for r in rows], dtype=float)
    return X, y, held, sessions, rates
