-- Money is whole cents. The ledger can only grow; every mistake is corrected by a new journal.
CREATE SCHEMA IF NOT EXISTS desk;
-- The bank and the vendor stand in for other companies. The desk never joins their tables or shares a transaction with them.
CREATE SCHEMA IF NOT EXISTS bank;
CREATE SCHEMA IF NOT EXISTS vendor;

CREATE TABLE IF NOT EXISTS desk.workspaces (
  id uuid PRIMARY KEY,
  auto_limit int NOT NULL DEFAULT 5000 CHECK (auto_limit >= 0),
  seen_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS desk.cases (
  ws uuid NOT NULL REFERENCES desk.workspaces ON DELETE CASCADE,
  id text NOT NULL,
  program text NOT NULL,
  rule text NOT NULL CHECK (rule IN ('by_day', 'count_day', 'by_month')),
  term_start date NOT NULL,
  term_end date NOT NULL,
  count_day date,
  released int NOT NULL CHECK (released > 0),
  left_on date NOT NULL,
  notice_on date NOT NULL,
  status text NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'running', 'paused', 'settled')),
  version int NOT NULL DEFAULT 1,
  cover text,
  note text,
  approved_shortfall int,
  approved_by text,
  worker uuid,
  lease_until timestamptz,
  settled_at timestamptz,
  CHECK (term_end > term_start),
  CHECK (rule <> 'count_day' OR count_day IS NOT NULL),
  PRIMARY KEY (ws, id)
);

CREATE TABLE IF NOT EXISTS desk.items (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  ws uuid NOT NULL,
  case_id text NOT NULL,
  kind text NOT NULL CHECK (kind IN ('order', 'claim', 'renewal')),
  what text NOT NULL,
  amount int NOT NULL CHECK (amount > 0),
  bought_on date NOT NULL,
  state text NOT NULL CHECK (state IN
    ('paid', 'sent', 'review', 'approved', 'ordered', 'shipped', 'active', 'cancelled', 'declined', 'stopped')),
  FOREIGN KEY (ws, case_id) REFERENCES desk.cases ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS items_case ON desk.items (ws, case_id);

CREATE TABLE IF NOT EXISTS desk.accounts (
  ws uuid NOT NULL,
  case_id text NOT NULL,
  name text NOT NULL CHECK (name IN ('district', 'wallet', 'held', 'spent', 'program_cost', 'family_owes')),
  balance int NOT NULL DEFAULT 0,
  -- Two requests can race for the same money; the second one fails here whatever the code above it believed.
  CHECK (name NOT IN ('wallet', 'held') OR balance >= 0),
  PRIMARY KEY (ws, case_id, name),
  FOREIGN KEY (ws, case_id) REFERENCES desk.cases ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS desk.journals (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  ws uuid NOT NULL,
  case_id text NOT NULL,
  key text NOT NULL,
  memo text NOT NULL,
  at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (ws, case_id, key),
  FOREIGN KEY (ws, case_id) REFERENCES desk.cases ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS desk.entries (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  journal_id bigint NOT NULL REFERENCES desk.journals ON DELETE CASCADE,
  ws uuid NOT NULL,
  case_id text NOT NULL,
  account text NOT NULL,
  amount int NOT NULL CHECK (amount <> 0),
  FOREIGN KEY (ws, case_id, account) REFERENCES desk.accounts
);
CREATE INDEX IF NOT EXISTS entries_journal ON desk.entries (journal_id);
CREATE INDEX IF NOT EXISTS entries_case ON desk.entries (ws, case_id);

CREATE TABLE IF NOT EXISTS desk.steps (
  ws uuid NOT NULL,
  case_id text NOT NULL,
  key text NOT NULL,
  detail text NOT NULL,
  done_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (ws, case_id, key),
  FOREIGN KEY (ws, case_id) REFERENCES desk.cases ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS desk.events (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  ws uuid NOT NULL,
  case_id text NOT NULL,
  at timestamptz NOT NULL DEFAULT clock_timestamp(),
  who text NOT NULL,
  what text NOT NULL,
  FOREIGN KEY (ws, case_id) REFERENCES desk.cases ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS events_case ON desk.events (ws, case_id);

CREATE TABLE IF NOT EXISTS bank.payments (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  ws uuid NOT NULL,
  key text NOT NULL,
  payee text NOT NULL,
  amount int NOT NULL CHECK (amount > 0),
  UNIQUE (ws, key)
);
CREATE TABLE IF NOT EXISTS bank.requests (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  ws uuid NOT NULL,
  key text NOT NULL,
  at timestamptz NOT NULL DEFAULT clock_timestamp(),
  payment_id bigint NOT NULL REFERENCES bank.payments ON DELETE CASCADE,
  repeated boolean NOT NULL
);
CREATE INDEX IF NOT EXISTS bank_requests_ws ON bank.requests (ws, key);
CREATE INDEX IF NOT EXISTS bank_requests_payment ON bank.requests (payment_id);
CREATE TABLE IF NOT EXISTS vendor.orders (
  ws uuid NOT NULL,
  item_id bigint NOT NULL,
  state text NOT NULL CHECK (state IN ('packing', 'shipped', 'cancelled')),
  PRIMARY KEY (ws, item_id)
);

CREATE OR REPLACE FUNCTION desk.post() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  UPDATE desk.accounts SET balance = balance + NEW.amount
   WHERE ws = NEW.ws AND case_id = NEW.case_id AND name = NEW.account;
  RETURN NULL;
END $$;
CREATE OR REPLACE TRIGGER entries_post AFTER INSERT ON desk.entries FOR EACH ROW EXECUTE FUNCTION desk.post();

CREATE OR REPLACE FUNCTION desk.balanced() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF (SELECT coalesce(sum(amount), 0) FROM desk.entries WHERE journal_id = NEW.journal_id) <> 0 THEN
    RAISE EXCEPTION 'journal % does not balance', NEW.journal_id USING ERRCODE = 'check_violation';
  END IF;
  RETURN NULL;
END $$;
DO $$ BEGIN
  CREATE CONSTRAINT TRIGGER entries_balanced AFTER INSERT ON desk.entries
    DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION desk.balanced();
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

CREATE OR REPLACE FUNCTION desk.no_change() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  -- Only clearing a whole visitor workspace may remove rows.
  IF TG_OP = 'DELETE' AND current_setting('desk.purge', true) = 'on' THEN RETURN OLD; END IF;
  RAISE EXCEPTION '% is append-only', TG_TABLE_NAME USING ERRCODE = 'insufficient_privilege';
END $$;
CREATE OR REPLACE TRIGGER entries_fixed BEFORE UPDATE OR DELETE ON desk.entries FOR EACH ROW EXECUTE FUNCTION desk.no_change();
CREATE OR REPLACE TRIGGER journals_fixed BEFORE UPDATE OR DELETE ON desk.journals FOR EACH ROW EXECUTE FUNCTION desk.no_change();
CREATE OR REPLACE TRIGGER events_fixed BEFORE UPDATE OR DELETE ON desk.events FOR EACH ROW EXECUTE FUNCTION desk.no_change();
