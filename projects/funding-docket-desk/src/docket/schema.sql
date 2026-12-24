DROP TABLE IF EXISTS events, documents, inbox, rules, files;
CREATE TABLE files (
  id text PRIMARY KEY, homeowner text NOT NULL, address text NOT NULL, city text NOT NULL,
  home_value int NOT NULL, balance int NOT NULL, investment int NOT NULL, funding_date date NOT NULL
);
CREATE TABLE rules (
  only_row bool PRIMARY KEY DEFAULT true CHECK (only_row),
  payoff_buffer_days int NOT NULL, insurance_days int NOT NULL, max_cltv int NOT NULL
);
CREATE TABLE inbox (
  id serial PRIMARY KEY, file_id text NOT NULL REFERENCES files, kind text NOT NULL, body text NOT NULL,
  handled bool NOT NULL DEFAULT false
);
CREATE TABLE documents (
  id serial PRIMARY KEY, file_id text NOT NULL REFERENCES files,
  kind text NOT NULL CHECK (kind IN ('payoff','insurance','tax')), body text NOT NULL, content_hash text NOT NULL,
  fields jsonb, read_by text, proposed bool NOT NULL DEFAULT false, accepted_note text, withdrawn bool NOT NULL DEFAULT false,
  UNIQUE (file_id, kind, content_hash)
);
CREATE INDEX documents_current ON documents (file_id, kind, id DESC) WHERE NOT withdrawn;
CREATE TABLE events (id serial PRIMARY KEY, file_id text REFERENCES files, message text NOT NULL);
