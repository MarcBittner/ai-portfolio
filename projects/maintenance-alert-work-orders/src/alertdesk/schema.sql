DROP TABLE IF EXISTS asset, reading, work_order, draft, eval_case, release CASCADE;
CREATE TABLE asset (id text PRIMARY KEY, name text NOT NULL, kind text NOT NULL, area text NOT NULL);
CREATE TABLE reading (asset_id text REFERENCES asset, hour int, vibration real, temperature real, current real,
  PRIMARY KEY (asset_id, hour));
CREATE TABLE work_order (id text PRIMARY KEY, kind text NOT NULL, mode text NOT NULL, title text NOT NULL,
  notes text NOT NULL, steps text[] NOT NULL, parts text[] NOT NULL, hours real NOT NULL);
CREATE INDEX work_order_text ON work_order USING gin (to_tsvector('english', title || ' ' || notes));
CREATE TABLE draft (id serial PRIMARY KEY, asset_id text REFERENCES asset, version text NOT NULL, body jsonb NOT NULL,
  ms real NOT NULL, status text NOT NULL DEFAULT 'waiting', correct_mode text);
CREATE TABLE eval_case (id serial PRIMARY KEY, kind text NOT NULL, features real[] NOT NULL, absolute real[] NOT NULL,
  label text NOT NULL, source text NOT NULL);
CREATE TABLE release (one boolean PRIMARY KEY DEFAULT true CHECK (one), version text NOT NULL);
