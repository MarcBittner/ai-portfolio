CREATE TABLE orgs (id serial PRIMARY KEY, name text NOT NULL UNIQUE);
CREATE TABLE users (
  id serial PRIMARY KEY,
  label text NOT NULL,
  role text NOT NULL CHECK (role IN ('researcher','reviewer','client')),
  org_id int REFERENCES orgs,
  CHECK ((role = 'client') = (org_id IS NOT NULL))
);
CREATE TABLE engagements (
  id serial PRIMARY KEY,
  org_id int NOT NULL REFERENCES orgs,
  name text NOT NULL,
  scope text NOT NULL
);
CREATE TABLE findings (
  id serial PRIMARY KEY,
  engagement_id int NOT NULL REFERENCES engagements ON DELETE CASCADE,
  author_id int NOT NULL REFERENCES users,
  title text NOT NULL,
  contract text NOT NULL,
  function_name text NOT NULL,
  impact text NOT NULL CHECK (impact IN ('low','medium','high','critical')),
  likelihood text NOT NULL CHECK (likelihood IN ('low','medium','high')),
  severity text NOT NULL CHECK (severity IN ('low','medium','high','critical')),
  description text NOT NULL,
  recommendation text NOT NULL,
  internal_notes text NOT NULL DEFAULT '',
  fix_commit text,
  status text NOT NULL DEFAULT 'draft'
    CHECK (status IN ('draft','in_review','published','fix_submitted','resolved')),
  search tsvector GENERATED ALWAYS AS
    (to_tsvector('english', title || ' ' || function_name || ' ' || description)) STORED
);
CREATE INDEX findings_search ON findings USING gin (search);
CREATE TABLE events (
  id serial PRIMARY KEY,
  finding_id int NOT NULL REFERENCES findings ON DELETE CASCADE,
  actor_id int NOT NULL REFERENCES users,
  action text NOT NULL,
  at timestamptz NOT NULL DEFAULT now()
);
