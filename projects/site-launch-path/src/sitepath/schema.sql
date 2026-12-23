DROP TABLE IF EXISTS audit, inbox, tasks, sites;
CREATE TABLE sites (
  id serial PRIMARY KEY,
  code text NOT NULL UNIQUE,
  name text NOT NULL,
  market text NOT NULL,
  target date NOT NULL
);
CREATE TABLE tasks (
  id serial PRIMARY KEY,
  site_id int NOT NULL REFERENCES sites,
  key text NOT NULL,
  done boolean NOT NULL DEFAULT false,
  overridden boolean NOT NULL DEFAULT false,
  blocked text,
  expected date,
  sequence int NOT NULL DEFAULT 0,
  UNIQUE (site_id, key)
);
CREATE TABLE inbox (
  event_id text PRIMARY KEY,
  site_id int NOT NULL REFERENCES sites,
  key text NOT NULL,
  status text NOT NULL,
  outcome text NOT NULL,
  detail text NOT NULL
);
CREATE TABLE audit (
  id serial PRIMARY KEY,
  site_id int NOT NULL REFERENCES sites,
  actor text NOT NULL,
  action text NOT NULL,
  at timestamptz NOT NULL,
  prev text NOT NULL,
  hash text NOT NULL
);
