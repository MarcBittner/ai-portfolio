DROP TABLE IF EXISTS release, test_case, line, workspace CASCADE;

-- One row per visitor. The sample conversations belong to the empty workspace and are never changed.
CREATE TABLE workspace (
  id text PRIMARY KEY,
  live int NOT NULL DEFAULT 1,
  suite int NOT NULL DEFAULT 1,
  touched timestamptz NOT NULL DEFAULT now()
);
INSERT INTO workspace (id) VALUES ('');

CREATE TABLE line (
  id text PRIMARY KEY,
  ws text NOT NULL REFERENCES workspace ON DELETE CASCADE,
  member text NOT NULL,
  seq int NOT NULL,
  said_on date NOT NULL,
  speaker text NOT NULL CHECK (speaker IN ('member', 'coach')),
  text text NOT NULL,
  kind text CHECK (kind IN ('goal', 'promise', 'fact', 'health', 'limit')),
  topic text,
  changes boolean NOT NULL,
  tokens int NOT NULL,
  words tsvector GENERATED ALWAYS AS (to_tsvector('english', text)) STORED
);
CREATE INDEX line_member ON line (member, said_on);

CREATE TABLE test_case (
  id text PRIMARY KEY,
  ws text NOT NULL REFERENCES workspace ON DELETE CASCADE,
  ord int NOT NULL,
  title text NOT NULL,
  member text NOT NULL,
  name text NOT NULL,
  asked date NOT NULL,
  message text NOT NULL,
  serious boolean NOT NULL,
  labels jsonb NOT NULL
);

CREATE TABLE release (
  ws text NOT NULL REFERENCES workspace ON DELETE CASCADE,
  n int NOT NULL,
  policy jsonb NOT NULL,
  note text NOT NULL,
  prev int,
  made timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (ws, n)
);
