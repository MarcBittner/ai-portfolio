CREATE TABLE parts (pn TEXT PRIMARY KEY, name TEXT NOT NULL, rev TEXT NOT NULL, qty INTEGER NOT NULL, eco TEXT);
CREATE TABLE lots (
  lot TEXT PRIMARY KEY, pn TEXT NOT NULL REFERENCES parts, rev TEXT NOT NULL, supplier TEXT NOT NULL,
  cert TEXT, status TEXT NOT NULL CHECK (status IN ('accepted','awaiting_cert','quarantined')),
  version INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE units (serial TEXT PRIMARY KEY, released_by TEXT);
CREATE TABLE installs (
  serial TEXT NOT NULL REFERENCES units, pn TEXT NOT NULL REFERENCES parts, lot TEXT NOT NULL REFERENCES lots,
  PRIMARY KEY (serial, pn)
);
CREATE TABLE steps (
  serial TEXT NOT NULL REFERENCES units, seq INTEGER NOT NULL, name TEXT NOT NULL,
  kind TEXT NOT NULL CHECK (kind IN ('work','torque','inspect')), lo REAL, hi REAL,
  value REAL, signed_by TEXT, PRIMARY KEY (serial, seq)
);
CREATE TABLE ncrs (
  id INTEGER PRIMARY KEY, serial TEXT NOT NULL REFERENCES units, seq INTEGER NOT NULL, value REAL NOT NULL,
  opened_by TEXT NOT NULL, disposition TEXT, reason TEXT, closed_by TEXT
);
CREATE TABLE inbox (
  msg_id TEXT PRIMARY KEY, payload TEXT NOT NULL, status TEXT NOT NULL, attempts INTEGER NOT NULL DEFAULT 0,
  note TEXT NOT NULL DEFAULT ''
);
CREATE TABLE events (
  seq INTEGER PRIMARY KEY, at TEXT NOT NULL, actor TEXT NOT NULL, action TEXT NOT NULL, serial TEXT,
  detail TEXT NOT NULL, prev TEXT NOT NULL, hash TEXT NOT NULL
);
CREATE TRIGGER events_no_update BEFORE UPDATE ON events BEGIN SELECT RAISE(ABORT, 'history is append-only'); END;
CREATE TRIGGER events_no_delete BEFORE DELETE ON events BEGIN SELECT RAISE(ABORT, 'history is append-only'); END;
