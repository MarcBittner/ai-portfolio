CREATE TABLE IF NOT EXISTS sandbox (id uuid PRIMARY KEY, idempotency boolean NOT NULL DEFAULT true, outbox boolean NOT NULL DEFAULT true,
  dedupe boolean NOT NULL DEFAULT true, locking boolean NOT NULL DEFAULT true, rls boolean NOT NULL DEFAULT true, created timestamptz NOT NULL DEFAULT clock_timestamp());;
CREATE TABLE IF NOT EXISTS account (sandbox uuid REFERENCES sandbox ON DELETE CASCADE, id text, firm text NOT NULL, label text NOT NULL,
  cents bigint NOT NULL, opening_cents bigint NOT NULL, PRIMARY KEY (sandbox, id));;
CREATE TABLE IF NOT EXISTS transfer (id bigserial PRIMARY KEY, sandbox uuid REFERENCES sandbox ON DELETE CASCADE, firm text NOT NULL,
  client_key text NOT NULL, from_id text NOT NULL, to_id text NOT NULL, cents bigint NOT NULL CHECK (cents > 0));;
CREATE TABLE IF NOT EXISTS idempotency (sandbox uuid REFERENCES sandbox ON DELETE CASCADE, firm text, key text, request text NOT NULL,
  transfer_id bigint, PRIMARY KEY (sandbox, firm, key));;
CREATE TABLE IF NOT EXISTS outbox (id bigserial PRIMARY KEY, sandbox uuid REFERENCES sandbox ON DELETE CASCADE, transfer_id bigint NOT NULL,
  published boolean NOT NULL DEFAULT false);;
CREATE TABLE IF NOT EXISTS statement_seen (sandbox uuid REFERENCES sandbox ON DELETE CASCADE, transfer_id bigint, PRIMARY KEY (sandbox, transfer_id));;
CREATE TABLE IF NOT EXISTS statement_line (id bigserial PRIMARY KEY, sandbox uuid REFERENCES sandbox ON DELETE CASCADE, transfer_id bigint NOT NULL);;
CREATE INDEX IF NOT EXISTS transfer_sandbox ON transfer (sandbox);;
CREATE INDEX IF NOT EXISTS outbox_sandbox ON outbox (sandbox);;
CREATE INDEX IF NOT EXISTS line_sandbox ON statement_line (sandbox);;
DO $$ BEGIN IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'teller') THEN CREATE ROLE teller NOLOGIN; END IF; END $$;;
GRANT SELECT ON account TO teller;;
ALTER TABLE account ENABLE ROW LEVEL SECURITY;;
DROP POLICY IF EXISTS own_firm ON account;;
CREATE POLICY own_firm ON account FOR SELECT TO teller USING (firm = current_setting('desk.firm', true));;
