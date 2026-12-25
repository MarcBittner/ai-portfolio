-- What was said is stored once. When it arrived is stored each time, and neither is updated or deleted
-- while a workspace lives, so any earlier state can be asked for again by its delivery number.
CREATE TABLE IF NOT EXISTS workspace (
  id      TEXT PRIMARY KEY,
  used    REAL NOT NULL,
  started TEXT NOT NULL CHECK (started IN ('sample', 'empty'))
);
CREATE TABLE IF NOT EXISTS message (
  id        INTEGER PRIMARY KEY,
  workspace TEXT NOT NULL REFERENCES workspace ON DELETE CASCADE,
  kind      TEXT NOT NULL CHECK (kind IN ('station', 'line', 'log', 'detection')),
  key       TEXT NOT NULL,
  revision  INTEGER NOT NULL,
  station   TEXT NOT NULL,
  hash      TEXT NOT NULL,
  body      TEXT NOT NULL,
  UNIQUE (workspace, hash)
);
CREATE TABLE IF NOT EXISTS delivery (
  workspace TEXT NOT NULL REFERENCES workspace ON DELETE CASCADE,
  seq       INTEGER NOT NULL,
  message   INTEGER NOT NULL REFERENCES message ON DELETE CASCADE,
  received  TEXT NOT NULL,
  PRIMARY KEY (workspace, seq)
) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS delivery_message ON delivery (message);
CREATE TABLE IF NOT EXISTS report (
  workspace TEXT NOT NULL REFERENCES workspace ON DELETE CASCADE,
  version   INTEGER NOT NULL,
  seq       INTEGER NOT NULL,
  sent      TEXT NOT NULL,
  cents     INTEGER NOT NULL,
  spots     INTEGER NOT NULL,
  lines     TEXT NOT NULL,
  PRIMARY KEY (workspace, version)
) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS refused (
  workspace TEXT NOT NULL REFERENCES workspace ON DELETE CASCADE,
  text      TEXT NOT NULL,
  reason    TEXT NOT NULL,
  received  TEXT NOT NULL
);
-- The visitor's own steps, so that a browser can rebuild its workspace after the server slept.
CREATE TABLE IF NOT EXISTS step (
  workspace TEXT NOT NULL REFERENCES workspace ON DELETE CASCADE,
  n         INTEGER NOT NULL,
  what      TEXT NOT NULL,
  PRIMARY KEY (workspace, n)
) WITHOUT ROWID;
