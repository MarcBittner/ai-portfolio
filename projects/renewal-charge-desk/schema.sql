CREATE TABLE IF NOT EXISTS communities (
  id int PRIMARY KEY,
  name text NOT NULL,
  price_cents int NOT NULL
);
CREATE TABLE IF NOT EXISTS subscriptions (
  member_id int PRIMARY KEY,
  community_id int NOT NULL REFERENCES communities,
  status text NOT NULL,
  next_renewal_at timestamptz NOT NULL
);
CREATE INDEX IF NOT EXISTS subscriptions_due ON subscriptions (next_renewal_at) WHERE status = 'active';
CREATE TABLE IF NOT EXISTS runs (
  id bigserial PRIMARY KEY,
  started_at timestamptz NOT NULL DEFAULT now()
);
-- Stands in for the card processor's own records.
CREATE TABLE IF NOT EXISTS processor_charges (
  id bigserial PRIMARY KEY,
  run_id bigint NOT NULL REFERENCES runs ON DELETE CASCADE,
  member_id int NOT NULL,
  amount_cents int NOT NULL,
  idempotency_key text NOT NULL UNIQUE
);
CREATE TABLE IF NOT EXISTS charge_intents (
  run_id bigint NOT NULL REFERENCES runs ON DELETE CASCADE,
  member_id int NOT NULL,
  idempotency_key text NOT NULL,
  PRIMARY KEY (run_id, member_id)
);
CREATE TABLE IF NOT EXISTS webhook_events (
  run_id bigint NOT NULL REFERENCES runs ON DELETE CASCADE,
  event_id text NOT NULL,
  PRIMARY KEY (run_id, event_id)
);
CREATE TABLE IF NOT EXISTS ledger (
  id bigserial PRIMARY KEY,
  run_id bigint NOT NULL REFERENCES runs ON DELETE CASCADE,
  member_id int NOT NULL,
  charge_id bigint NOT NULL,
  amount_cents int NOT NULL
);
CREATE INDEX IF NOT EXISTS ledger_run_member ON ledger (run_id, member_id);
