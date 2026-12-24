CREATE TABLE IF NOT EXISTS candidates (
  id serial PRIMARY KEY,
  name text NOT NULL,
  dob date NOT NULL,
  state text NOT NULL
);
CREATE TABLE IF NOT EXISTS orders (
  id serial PRIMARY KEY,
  candidate_id int NOT NULL REFERENCES candidates ON DELETE CASCADE,
  position text NOT NULL,
  stage text NOT NULL DEFAULT 'awaiting_consent'
    CHECK (stage IN ('awaiting_consent','review','cleared','pre_adverse','final_adverse')),
  opened_at timestamptz NOT NULL,
  notice_sent_at timestamptz,
  wait_until date,
  disputed boolean NOT NULL DEFAULT false,
  notice text NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS orders_open ON orders (opened_at) WHERE stage NOT IN ('cleared','final_adverse');
CREATE TABLE IF NOT EXISTS consents (
  order_id int PRIMARY KEY REFERENCES orders ON DELETE CASCADE,
  typed_name text NOT NULL,
  disclosure_version text NOT NULL,
  signed_at timestamptz NOT NULL
);
CREATE TABLE IF NOT EXISTS checks (
  id serial PRIMARY KEY,
  order_id int NOT NULL REFERENCES orders ON DELETE CASCADE,
  kind text NOT NULL,
  status text NOT NULL DEFAULT 'waiting' CHECK (status IN ('waiting','clear','records'))
);
CREATE INDEX IF NOT EXISTS checks_order ON checks (order_id);
CREATE TABLE IF NOT EXISTS records (
  id serial PRIMARY KEY,
  check_id int NOT NULL REFERENCES checks ON DELETE CASCADE,
  court text NOT NULL,
  case_number text NOT NULL,
  name_on_record text NOT NULL,
  dob_on_record date,
  offense text NOT NULL,
  disposition text NOT NULL CHECK (disposition IN ('convicted','dismissed','pending','expunged')),
  disposed_on date NOT NULL,
  reviewer_decision text CHECK (reviewer_decision IN ('include','exclude')),
  reviewer_reason text NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS records_check ON records (check_id);
CREATE TABLE IF NOT EXISTS events (
  id bigserial PRIMARY KEY,
  order_id int NOT NULL REFERENCES orders ON DELETE CASCADE,
  at timestamptz NOT NULL DEFAULT now(),
  actor text NOT NULL,
  what text NOT NULL
);
CREATE INDEX IF NOT EXISTS events_order ON events (order_id, id);
