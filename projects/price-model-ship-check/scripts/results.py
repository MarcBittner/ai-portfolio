"""The one SQLite file the page reads: test cars, both prices for each, what moved them, practice sums."""

SCHEMA = """
CREATE TABLE test_cars (car_id INTEGER PRIMARY KEY, sold_on TEXT, seller INTEGER, kind TEXT, model_line TEXT,
  age_years REAL, miles INTEGER, grade REAL, drive TEXT, region TEXT, seller_type TEXT, warning_lights INTEGER,
  body_damage INTEGER, mechanical_damage INTEGER, frame_damage INTEGER, paid REAL);
CREATE TABLE prices (car_id INTEGER, version TEXT, price REAL, base REAL, c0 REAL, c1 REAL, c2 REAL, c3 REAL,
  c4 REAL, c5 REAL, c6 REAL, c7 REAL, c8 REAL, c9 REAL, c10 REAL, c11 REAL, PRIMARY KEY (car_id, version))
  WITHOUT ROWID;
CREATE TABLE practice (release_no INTEGER PRIMARY KEY, what TEXT, held_out INTEGER, bad INTEGER,
  true_worst REAL, worst_kind TEXT);
CREATE TABLE practice_sums (release_no INTEGER, kind TEXT, seller INTEGER, cars INTEGER, old_sum REAL,
  new_sum REAL, PRIMARY KEY (release_no, kind, seller)) WITHOUT ROWID;
CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT);
"""
