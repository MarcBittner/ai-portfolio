CREATE TABLE IF NOT EXISTS respondents (
  id INTEGER PRIMARY KEY,
  age_group TEXT NOT NULL,
  gender TEXT NOT NULL,
  region TEXT NOT NULL,
  education TEXT NOT NULL,
  heard INTEGER NOT NULL CHECK (heard IN (0, 1)),
  would_enroll INTEGER NOT NULL CHECK (would_enroll IN (0, 1))
);

CREATE TABLE IF NOT EXISTS targets (
  variable TEXT NOT NULL,
  level TEXT NOT NULL,
  share REAL NOT NULL,
  PRIMARY KEY (variable, level)
);

CREATE TABLE IF NOT EXISTS runs (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%d %H:%M:%S', 'now')),
  variables TEXT NOT NULL,
  cap REAL NOT NULL,
  iterations INTEGER NOT NULL,
  max_gap REAL NOT NULL,
  design_effect REAL NOT NULL,
  effective_n REAL NOT NULL,
  min_weight REAL NOT NULL,
  max_weight REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS weights (
  run_id INTEGER NOT NULL REFERENCES runs (id) ON DELETE CASCADE,
  respondent_id INTEGER NOT NULL REFERENCES respondents (id),
  weight REAL NOT NULL,
  PRIMARY KEY (run_id, respondent_id)
);
