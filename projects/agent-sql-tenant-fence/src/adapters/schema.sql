DROP SCHEMA IF EXISTS ledger CASCADE;
CREATE SCHEMA ledger;
SET LOCAL search_path = ledger;

CREATE TABLE platforms (id int PRIMARY KEY, name text NOT NULL, tax_id text NOT NULL);
CREATE TABLE merchants (
  id int PRIMARY KEY, platform_id int NOT NULL REFERENCES platforms, legal_name text NOT NULL, category text NOT NULL,
  state text NOT NULL, tax_id text NOT NULL, opened_on date NOT NULL);
CREATE TABLE payers (
  id int PRIMARY KEY, merchant_id int NOT NULL REFERENCES merchants, full_name text NOT NULL, email text NOT NULL, phone text);
CREATE TABLE payments (
  id int PRIMARY KEY, platform_id int NOT NULL REFERENCES platforms, merchant_id int NOT NULL REFERENCES merchants,
  payer_id int NOT NULL REFERENCES payers, amount_cents int NOT NULL, method text NOT NULL, status text NOT NULL,
  card_last4 text, memo text, created_at timestamptz NOT NULL);
CREATE TABLE payouts (
  id int PRIMARY KEY, platform_id int NOT NULL REFERENCES platforms, merchant_id int NOT NULL REFERENCES merchants,
  amount_cents int NOT NULL, status text NOT NULL, failure_reason text, bank_account text NOT NULL,
  account_holder text NOT NULL, arrival_on date NOT NULL);
CREATE TABLE return_codes (code text PRIMARY KEY, meaning text NOT NULL, can_retry boolean NOT NULL);
CREATE TABLE ach_returns (
  id int PRIMARY KEY, payment_id int NOT NULL REFERENCES payments, code text NOT NULL REFERENCES return_codes, returned_at timestamptz NOT NULL);
CREATE TABLE webhook_secrets (id int PRIMARY KEY, platform_id int NOT NULL REFERENCES platforms, secret text NOT NULL);

CREATE INDEX ON merchants (platform_id);
CREATE INDEX ON payers (merchant_id);
CREATE INDEX ON payments (platform_id, merchant_id, created_at);
CREATE INDEX ON payouts (platform_id, merchant_id, arrival_on);
CREATE INDEX ON ach_returns (payment_id);

-- Second wall: even a query that slips past the rewriter meets column grants and row security here.
GRANT USAGE ON SCHEMA ledger TO agent_reader, proof_reader;
GRANT SELECT (id, name) ON platforms TO agent_reader, proof_reader;
GRANT SELECT (id, platform_id, legal_name, category, state, opened_on) ON merchants TO agent_reader, proof_reader;
GRANT SELECT ON payers, payments, ach_returns, return_codes TO agent_reader, proof_reader;
GRANT SELECT (id, platform_id, merchant_id, amount_cents, status, failure_reason, account_holder, arrival_on) ON payouts TO agent_reader, proof_reader;

CREATE FUNCTION caller_platform() RETURNS int STABLE LANGUAGE sql AS $$ SELECT current_setting('app.platform_id')::int $$;
CREATE FUNCTION caller_may_see(merchant int) RETURNS boolean STABLE LANGUAGE sql AS
  $$ SELECT current_setting('app.merchant_ids') = '*' OR merchant = ANY (string_to_array(nullif(current_setting('app.merchant_ids'), '*'), ',')::int[]) $$;

ALTER TABLE platforms ENABLE ROW LEVEL SECURITY;
ALTER TABLE merchants ENABLE ROW LEVEL SECURITY;
ALTER TABLE payers ENABLE ROW LEVEL SECURITY;
ALTER TABLE payments ENABLE ROW LEVEL SECURITY;
ALTER TABLE payouts ENABLE ROW LEVEL SECURITY;
ALTER TABLE ach_returns ENABLE ROW LEVEL SECURITY;
CREATE POLICY agent ON platforms TO agent_reader USING (id = ledger.caller_platform());
CREATE POLICY agent ON merchants TO agent_reader USING (platform_id = ledger.caller_platform() AND ledger.caller_may_see(id));
CREATE POLICY agent ON payers TO agent_reader USING (merchant_id IN (SELECT m.id FROM ledger.merchants m));
CREATE POLICY agent ON payments TO agent_reader USING (platform_id = ledger.caller_platform() AND ledger.caller_may_see(merchant_id));
CREATE POLICY agent ON payouts TO agent_reader USING (platform_id = ledger.caller_platform() AND ledger.caller_may_see(merchant_id));
CREATE POLICY agent ON ach_returns TO agent_reader USING (payment_id IN (SELECT p.id FROM ledger.payments p));
CREATE POLICY proof ON platforms TO proof_reader USING (true);
CREATE POLICY proof ON merchants TO proof_reader USING (true);
CREATE POLICY proof ON payers TO proof_reader USING (true);
CREATE POLICY proof ON payments TO proof_reader USING (true);
CREATE POLICY proof ON payouts TO proof_reader USING (true);
CREATE POLICY proof ON ach_returns TO proof_reader USING (true);
