CREATE TABLE applications (
  id            serial PRIMARY KEY,
  source        text NOT NULL,
  external_id   text NOT NULL,
  property      text NOT NULL,
  unit          text NOT NULL,
  applicant     text NOT NULL,
  email         text NOT NULL,
  monthly_income integer NOT NULL,
  score         integer NOT NULL,
  verdict       text NOT NULL CHECK (verdict IN ('clear','review','hold')),
  flags         jsonb NOT NULL DEFAULT '[]',
  UNIQUE (source, external_id)
);
CREATE TABLE documents (
  id             serial PRIMARY KEY,
  application_id integer NOT NULL REFERENCES applications(id),
  kind           text NOT NULL,
  hash           text NOT NULL,
  tool           text NOT NULL,
  created        text NOT NULL,
  modified       text NOT NULL
);
CREATE INDEX documents_hash ON documents(hash);
CREATE TABLE dead_letters (
  id     serial PRIMARY KEY,
  source text NOT NULL,
  reason text NOT NULL,
  raw    text NOT NULL
);
CREATE TABLE deliveries (
  id          serial PRIMARY KEY,
  source      text NOT NULL,
  external_id text NOT NULL,
  outcome     text NOT NULL CHECK (outcome IN ('accepted','duplicate','dead_letter'))
);
