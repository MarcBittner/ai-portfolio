PRAGMA foreign_keys = ON;

CREATE TABLE person (
  id    TEXT PRIMARY KEY,
  title TEXT NOT NULL,
  role  TEXT NOT NULL CHECK (role IN ('worker', 'supervisor'))
);

-- Each of the three choices is one row. A new version is a new row, never a change.
CREATE TABLE rule (
  choice     TEXT    NOT NULL,
  version    INTEGER NOT NULL,
  max_tries  INTEGER NOT NULL,
  new_screw  INTEGER NOT NULL,
  tight_min  REAL    NOT NULL,
  tight_max  REAL    NOT NULL,
  turn_min   REAL    NOT NULL,
  turn_max   REAL    NOT NULL,
  valid_from TEXT    NOT NULL,
  PRIMARY KEY (choice, version)
);

-- One row for each press that wrote something: the same press sent twice finds its key here.
CREATE TABLE press (
  key TEXT PRIMARY KEY,
  at  TEXT NOT NULL
);

-- The record of every unit. It only grows.
CREATE TABLE record (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  press_key  TEXT    NOT NULL,
  unit       TEXT    NOT NULL,
  station    INTEGER NOT NULL CHECK (station BETWEEN 1 AND 5),
  kind       TEXT    NOT NULL CHECK (kind IN ('step_done', 'reading', 'hold', 'repair', 'release')),
  who        TEXT    NOT NULL REFERENCES person (id),
  at         TEXT    NOT NULL,
  part_lot   TEXT,
  tightness  REAL,
  turn       REAL,
  turn_total REAL,
  try_no     INTEGER,
  verdict    TEXT,
  rule       TEXT,
  hold_id    INTEGER REFERENCES record (id),
  note       TEXT    NOT NULL DEFAULT ''
);
CREATE INDEX record_unit ON record (unit, station, kind);
CREATE UNIQUE INDEX one_step_done ON record (unit, station) WHERE kind = 'step_done';
CREATE UNIQUE INDEX one_release ON record (hold_id) WHERE kind = 'release';

CREATE TRIGGER record_no_update BEFORE UPDATE ON record BEGIN SELECT RAISE(ABORT, 'the record can only grow'); END;
CREATE TRIGGER record_no_delete BEFORE DELETE ON record BEGIN SELECT RAISE(ABORT, 'the record can only grow'); END;
CREATE TRIGGER rule_no_update BEFORE UPDATE ON rule BEGIN SELECT RAISE(ABORT, 'a rule gets a new version'); END;
CREATE TRIGGER rule_no_delete BEFORE DELETE ON rule BEGIN SELECT RAISE(ABORT, 'a rule gets a new version'); END;
CREATE TRIGGER press_no_update BEFORE UPDATE ON press BEGIN SELECT RAISE(ABORT, 'a press stays'); END;
CREATE TRIGGER press_no_delete BEFORE DELETE ON press BEGIN SELECT RAISE(ABORT, 'a press stays'); END;
