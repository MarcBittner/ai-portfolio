DROP TABLE IF EXISTS documents, extractions, programs, runs;
CREATE TABLE documents (
  id serial PRIMARY KEY, batch text NOT NULL, source_type text NOT NULL, published date NOT NULL,
  title text NOT NULL, body text NOT NULL, UNIQUE (source_type, title, body)
);
CREATE TABLE runs (
  id serial PRIMARY KEY, batch text NOT NULL, started timestamptz NOT NULL DEFAULT now(), finished timestamptz,
  status text NOT NULL DEFAULT 'running', steps jsonb NOT NULL DEFAULT '[]', checks jsonb NOT NULL DEFAULT '[]',
  changes jsonb NOT NULL DEFAULT '[]'
);
CREATE TABLE extractions (
  document_id int PRIMARY KEY REFERENCES documents(id), run_id int NOT NULL REFERENCES runs(id),
  record jsonb, reader text NOT NULL, note text NOT NULL DEFAULT ''
);
CREATE TABLE programs (
  id serial PRIMARY KEY, name text NOT NULL, aliases text[] NOT NULL, sponsor text NOT NULL, originator text NOT NULL,
  target text NOT NULL, indication text NOT NULL, phase int NOT NULL, updated date NOT NULL, documents int[] NOT NULL,
  UNIQUE (name, indication)
);
