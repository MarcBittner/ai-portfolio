CREATE TABLE IF NOT EXISTS requests (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  intake_key text UNIQUE,
  patient text NOT NULL,
  dob date NOT NULL,
  requester text NOT NULL,
  requester_type text NOT NULL,
  purpose text NOT NULL,
  letter text NOT NULL,
  received date NOT NULL,
  due date NOT NULL,
  status text NOT NULL,
  scope_types text[] NOT NULL,
  scope_from date NOT NULL,
  scope_to date NOT NULL,
  auth jsonb,
  chart_id bigint,
  released_at timestamptz,
  package jsonb
);
CREATE INDEX IF NOT EXISTS requests_queue ON requests (status, due, id);
CREATE INDEX IF NOT EXISTS requests_due ON requests (due, id);
CREATE TABLE IF NOT EXISTS charts (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  source text NOT NULL,
  mrn text NOT NULL,
  name text NOT NULL,
  dob date NOT NULL,
  address text NOT NULL,
  person text NOT NULL
);
CREATE INDEX IF NOT EXISTS charts_dob ON charts (dob);
CREATE TABLE IF NOT EXISTS documents (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  person text NOT NULL,
  source text NOT NULL,
  title text NOT NULL,
  kind text NOT NULL,
  category text,
  service_date date NOT NULL,
  pages int NOT NULL
);
CREATE INDEX IF NOT EXISTS documents_person ON documents (person, service_date);
CREATE TABLE IF NOT EXISTS audit (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  request_id bigint NOT NULL REFERENCES requests(id) ON DELETE CASCADE,
  at timestamptz NOT NULL DEFAULT now(),
  event text NOT NULL
);
CREATE INDEX IF NOT EXISTS audit_request ON audit (request_id, id);
