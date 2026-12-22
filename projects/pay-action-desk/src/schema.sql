CREATE TABLE IF NOT EXISTS members (
  id text PRIMARY KEY,
  name text NOT NULL,
  unit text NOT NULL,
  base_cents integer NOT NULL,
  housing_cents integer NOT NULL,
  special_cents integer NOT NULL
);
CREATE TABLE IF NOT EXISTS actions (
  id text PRIMARY KEY,
  member_id text NOT NULL REFERENCES members(id),
  type text NOT NULL CHECK (type IN ('promotion','housing','special')),
  status text NOT NULL CHECK (status IN ('draft','returned','submitted','approved','posted')),
  old_cents integer NOT NULL,
  new_cents integer NOT NULL CHECK (new_cents >= 0),
  effective date NOT NULL,
  document text,
  submitted_by text,
  version integer NOT NULL DEFAULT 1
);
CREATE UNIQUE INDEX IF NOT EXISTS one_open_action_per_item ON actions (member_id, type) WHERE status <> 'posted';
CREATE TABLE IF NOT EXISTS history (
  seq serial PRIMARY KEY,
  action_id text NOT NULL REFERENCES actions(id),
  actor text NOT NULL,
  event text NOT NULL,
  at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS pay_runs (
  period date PRIMARY KEY,
  actor text NOT NULL,
  action_count integer NOT NULL,
  total_cents integer NOT NULL
);
