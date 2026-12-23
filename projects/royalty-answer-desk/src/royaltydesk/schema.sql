DROP TABLE IF EXISTS audit, approvals, runs, statements, clauses, artists CASCADE;
CREATE TABLE artists (
  id serial PRIMARY KEY, name text UNIQUE NOT NULL, share_pct numeric NOT NULL, reserve_pct numeric NOT NULL,
  advance numeric NOT NULL, recouped_before numeric NOT NULL, term_ends date NOT NULL, hold_reason text);
CREATE TABLE clauses (
  id serial PRIMARY KEY, artist_id int NOT NULL REFERENCES artists, ref text NOT NULL, kind text NOT NULL,
  title text NOT NULL, body text NOT NULL);
CREATE TABLE statements (
  id serial PRIMARY KEY, artist_id int NOT NULL REFERENCES artists, period text NOT NULL, service text NOT NULL,
  territory text NOT NULL, streams bigint NOT NULL, gross numeric(12,2) NOT NULL);
CREATE INDEX ON statements (artist_id, period);
CREATE TABLE approvals (
  id serial PRIMARY KEY, artist_id int NOT NULL REFERENCES artists, period text NOT NULL, amount numeric(12,2) NOT NULL,
  status text NOT NULL DEFAULT 'waiting', UNIQUE (artist_id, period));
CREATE TABLE audit (id serial PRIMARY KEY, at timestamptz NOT NULL DEFAULT now(), actor text NOT NULL, event text NOT NULL);
CREATE TABLE runs (id serial PRIMARY KEY, outcome text NOT NULL, ms int NOT NULL);
