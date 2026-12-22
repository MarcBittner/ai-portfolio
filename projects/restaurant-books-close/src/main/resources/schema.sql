CREATE TABLE IF NOT EXISTS account (
  code text PRIMARY KEY,
  name text NOT NULL,
  kind text NOT NULL CHECK (kind IN ('asset','liability','equity','income','expense'))
);

CREATE TABLE IF NOT EXISTS journal_entry (
  id bigserial PRIMARY KEY,
  business_date date NOT NULL,
  source text NOT NULL,
  source_ref text NOT NULL,
  memo text NOT NULL,
  request_hash text NOT NULL,
  UNIQUE (source, source_ref)
);

CREATE TABLE IF NOT EXISTS journal_line (
  id bigserial PRIMARY KEY,
  entry_id bigint NOT NULL REFERENCES journal_entry(id),
  account_code text NOT NULL REFERENCES account(code),
  amount_cents bigint NOT NULL CHECK (amount_cents <> 0)
);

CREATE TABLE IF NOT EXISTS feed_record (
  source text NOT NULL,
  external_id text NOT NULL,
  payload_hash text NOT NULL,
  payload text NOT NULL,
  times_received int NOT NULL DEFAULT 1,
  state text NOT NULL DEFAULT 'new',
  matched_to text,
  entry_id bigint REFERENCES journal_entry(id),
  PRIMARY KEY (source, external_id)
);

CREATE TABLE IF NOT EXISTS exception_item (
  id bigserial PRIMARY KEY,
  ref text NOT NULL UNIQUE,
  kind text NOT NULL,
  title text NOT NULL,
  detail text NOT NULL,
  subject text NOT NULL,
  amount_cents bigint NOT NULL,
  suggestion text,
  status text NOT NULL DEFAULT 'open',
  resolution text
);

CREATE TABLE IF NOT EXISTS closed_month (month text PRIMARY KEY);

-- Invariants live in the database so that no caller, including a future service, can skip them.
CREATE OR REPLACE FUNCTION entry_balances() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE target bigint; total numeric; n int;
BEGIN
  IF TG_TABLE_NAME = 'journal_entry' THEN target := NEW.id; ELSE target := NEW.entry_id; END IF;
  SELECT coalesce(sum(amount_cents),0), count(*) INTO total, n FROM journal_line WHERE entry_id = target;
  IF total <> 0 OR n < 2 THEN
    RAISE EXCEPTION 'ledger: entry does not balance' USING ERRCODE = 'check_violation';
  END IF;
  RETURN NULL;
END $$;

CREATE OR REPLACE FUNCTION append_only() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  RAISE EXCEPTION 'ledger: posted rows cannot be changed or deleted' USING ERRCODE = 'check_violation';
END $$;

CREATE OR REPLACE FUNCTION month_open() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF EXISTS (SELECT 1 FROM closed_month WHERE month = to_char(NEW.business_date,'YYYY-MM')) THEN
    RAISE EXCEPTION 'ledger: the month is closed' USING ERRCODE = 'check_violation';
  END IF;
  RETURN NEW;
END $$;

DROP TRIGGER IF EXISTS entry_balanced ON journal_entry;
CREATE CONSTRAINT TRIGGER entry_balanced AFTER INSERT ON journal_entry
  DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION entry_balances();
DROP TRIGGER IF EXISTS line_balanced ON journal_line;
CREATE CONSTRAINT TRIGGER line_balanced AFTER INSERT ON journal_line
  DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION entry_balances();
DROP TRIGGER IF EXISTS entry_fixed ON journal_entry;
CREATE TRIGGER entry_fixed BEFORE UPDATE OR DELETE ON journal_entry FOR EACH ROW EXECUTE FUNCTION append_only();
DROP TRIGGER IF EXISTS line_fixed ON journal_line;
CREATE TRIGGER line_fixed BEFORE UPDATE OR DELETE ON journal_line FOR EACH ROW EXECUTE FUNCTION append_only();
DROP TRIGGER IF EXISTS entry_month ON journal_entry;
CREATE TRIGGER entry_month BEFORE INSERT ON journal_entry FOR EACH ROW EXECUTE FUNCTION month_open();
