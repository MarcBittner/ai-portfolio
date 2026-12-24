CREATE TABLE workspaces (
  id TEXT PRIMARY KEY,
  started TEXT NOT NULL,
  touched INTEGER NOT NULL
);
CREATE TABLE revisions (
  ws TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
  n INTEGER NOT NULL,
  usfm TEXT NOT NULL,
  note TEXT NOT NULL,
  PRIMARY KEY (ws, n)
);
CREATE TABLE uploads (
  ws TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
  id TEXT NOT NULL,
  device TEXT NOT NULL,
  base INTEGER NOT NULL,
  size INTEGER NOT NULL,
  sha TEXT NOT NULL,
  received INTEGER NOT NULL DEFAULT 0,
  data BLOB NOT NULL DEFAULT x'',
  receipt TEXT,
  PRIMARY KEY (ws, id),
  FOREIGN KEY (ws, base) REFERENCES revisions(ws, n)
);
CREATE TABLE conflicts (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ws TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
  chapter INTEGER NOT NULL,
  first INTEGER NOT NULL,
  last INTEGER NOT NULL,
  reason TEXT NOT NULL,
  why TEXT NOT NULL,
  incoming TEXT NOT NULL,
  device TEXT NOT NULL,
  decision TEXT,
  UNIQUE (ws, chapter, first, last, incoming)
);
CREATE TABLE checks (
  ws TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
  wording TEXT NOT NULL,
  PRIMARY KEY (ws, wording)
);
CREATE TABLE releases (
  ws TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
  n INTEGER NOT NULL,
  revision INTEGER NOT NULL,
  sha TEXT NOT NULL,
  usfm TEXT NOT NULL,
  PRIMARY KEY (ws, n),
  UNIQUE (ws, sha)
);
