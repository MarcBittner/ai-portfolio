"""Raw tables to patient-week features in SQL. Every feature uses only rows at or before the week it describes."""

import sqlite3

SCHEMA = """
CREATE TABLE patients(patient_id INTEGER PRIMARY KEY, diagnosis TEXT, scale TEXT, failed_trials INTEGER, augmented INTEGER, pattern INTEGER);
CREATE TABLE visits(patient_id INTEGER, week INTEGER, score REAL, PRIMARY KEY(patient_id, week));
CREATE TABLE wearable_week(patient_id INTEGER, week INTEGER, days_worn INTEGER, sleep_hours REAL, sleep_irregularity REAL, steps INTEGER, PRIMARY KEY(patient_id, week));
CREATE TABLE voice_week(patient_id INTEGER, week INTEGER, speech_rate REAL, pause_ratio REAL, PRIMARY KEY(patient_id, week));
CREATE TABLE events(patient_id INTEGER, week INTEGER, kind TEXT);
CREATE INDEX events_pw ON events(patient_id, week);
"""

FEATURES_SQL = """
WITH RECURSIVE weeks(week) AS (SELECT 0 UNION ALL SELECT week + 1 FROM weeks WHERE week < 25),
grid AS (SELECT p.*, w.week FROM patients p CROSS JOIN weeks w),
joined AS (
  SELECT g.patient_id, g.week, g.diagnosis, g.scale, g.failed_trials, g.augmented,
         v.score,
         (SELECT score FROM visits b WHERE b.patient_id = g.patient_id AND b.week = 0) AS baseline,
         (SELECT score FROM visits l WHERE l.patient_id = g.patient_id AND l.week <= g.week ORDER BY l.week DESC LIMIT 1) AS last_score,
         g.week - (SELECT MAX(week) FROM visits l WHERE l.patient_id = g.patient_id AND l.week <= g.week) AS weeks_since_score,
         x.days_worn, x.sleep_hours, x.sleep_irregularity, x.steps, s.speech_rate, s.pause_ratio,
         (SELECT COUNT(*) FROM events e WHERE e.patient_id = g.patient_id AND e.week <= g.week) AS prior_events,
         EXISTS(SELECT 1 FROM events e WHERE e.patient_id = g.patient_id AND e.week > g.week AND e.week <= g.week + 4) AS event_next_4w
  FROM grid g
  LEFT JOIN visits v USING (patient_id, week)
  LEFT JOIN wearable_week x USING (patient_id, week)
  LEFT JOIN voice_week s USING (patient_id, week)
)
SELECT *,
  last_score / baseline AS score_ratio,
  COALESCE(days_worn, 0) / 7.0 AS wear_fraction,
  AVG(sleep_hours) OVER recent - AVG(sleep_hours) OVER own_start AS sleep_change,
  AVG(sleep_irregularity) OVER recent AS irregularity,
  AVG(steps) OVER recent / AVG(steps) OVER own_start AS steps_ratio,
  AVG(speech_rate) OVER recent / AVG(speech_rate) OVER own_start AS speech_ratio,
  AVG(pause_ratio) OVER recent - AVG(pause_ratio) OVER own_start AS pause_change
FROM joined
WINDOW recent AS (PARTITION BY patient_id ORDER BY week ROWS BETWEEN 2 PRECEDING AND CURRENT ROW),
       own_start AS (PARTITION BY patient_id ORDER BY week ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)
ORDER BY patient_id, week
"""


def load(tables):
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA)
    for name, rows in tables.items():
        if rows and name != "counterfactual":
            db.executemany(f"INSERT INTO {name} VALUES ({','.join('?' * len(rows[0]))})", rows)
    return db


def features(db):
    return [dict(r) for r in db.execute(FEATURES_SQL)]
