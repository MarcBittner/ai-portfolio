CREATE TABLE source (id TEXT PRIMARY KEY, name TEXT NOT NULL, connector TEXT NOT NULL);
CREATE TABLE record (
  catalog_id TEXT PRIMARY KEY,
  source_id TEXT NOT NULL REFERENCES source(id),
  source_key TEXT NOT NULL,
  state TEXT NOT NULL CHECK (state IN ('live', 'retired')),
  access TEXT NOT NULL CHECK (access IN ('public', 'restricted public', 'non-public')),
  body TEXT NOT NULL CHECK (json_valid(body)),
  links INTEGER NOT NULL,
  listed_on TEXT NOT NULL,
  UNIQUE (source_id, source_key));
CREATE TABLE alias (
  source_id TEXT NOT NULL REFERENCES source(id),
  old_key TEXT NOT NULL,
  catalog_id TEXT NOT NULL REFERENCES record(catalog_id) ON DELETE CASCADE,
  position INTEGER NOT NULL,
  PRIMARY KEY (source_id, old_key));
CREATE TABLE harvest (
  source_id TEXT NOT NULL REFERENCES source(id),
  night TEXT NOT NULL,
  declared INTEGER,
  complete INTEGER NOT NULL,
  problem TEXT NOT NULL,
  log TEXT NOT NULL,
  resume TEXT,
  PRIMARY KEY (source_id, night));
CREATE TABLE harvest_row (
  source_id TEXT NOT NULL,
  night TEXT NOT NULL,
  position INTEGER NOT NULL,
  source_key TEXT,
  body TEXT,
  withdrawn_reason TEXT,
  PRIMARY KEY (source_id, night, position),
  FOREIGN KEY (source_id, night) REFERENCES harvest(source_id, night) ON DELETE CASCADE);
CREATE TABLE decision (
  source_id TEXT NOT NULL REFERENCES source(id),
  question_id TEXT NOT NULL,
  answer TEXT NOT NULL,
  note TEXT NOT NULL,
  PRIMARY KEY (source_id, question_id));
CREATE TABLE release (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  source_id TEXT NOT NULL REFERENCES source(id),
  automatic INTEGER NOT NULL,
  made_at TEXT NOT NULL,
  summary TEXT NOT NULL,
  notes TEXT NOT NULL,
  undone INTEGER NOT NULL DEFAULT 0);
CREATE TABLE release_change (
  release_id INTEGER NOT NULL REFERENCES release(id) ON DELETE CASCADE,
  catalog_id TEXT NOT NULL,
  action TEXT NOT NULL,
  before TEXT,
  after TEXT NOT NULL,
  PRIMARY KEY (release_id, catalog_id));
CREATE TABLE policy (id INTEGER PRIMARY KEY CHECK (id = 1), nights INTEGER NOT NULL, limit_percent REAL NOT NULL);
