-- Our books. The bank below is another system: its rows commit on their own connection.
CREATE TABLE IF NOT EXISTS checks (
  id text PRIMARY KEY,
  owner text NOT NULL,
  request_key text NOT NULL,
  payer text NOT NULL,
  payee text NOT NULL,
  amount_cents bigint NOT NULL CHECK (amount_cents > 0),
  memo text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (owner, request_key)
);

-- Whatever ends a check is a claim on it: a deposit, a paper copy or a void.
CREATE TABLE IF NOT EXISTS claims (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  check_id text NOT NULL REFERENCES checks ON DELETE CASCADE,
  kind text NOT NULL CHECK (kind IN ('instant', 'ach', 'paper', 'void')),
  state text NOT NULL CHECK (state IN ('claimed', 'unknown', 'done', 'refused', 'cancelled', 'returned')),
  reference text NOT NULL UNIQUE,
  reason text,
  created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
  updated_at timestamptz NOT NULL DEFAULT clock_timestamp()
);
CREATE UNIQUE INDEX IF NOT EXISTS one_live_claim_per_check
  ON claims (check_id) WHERE state IN ('claimed', 'unknown', 'done');
CREATE INDEX IF NOT EXISTS claims_to_recover ON claims (updated_at) WHERE state IN ('claimed', 'unknown') AND kind IN ('instant', 'ach');

CREATE TABLE IF NOT EXISTS entries (
  claim_id bigint NOT NULL REFERENCES claims ON DELETE CASCADE,
  step text NOT NULL CHECK (step IN ('paid', 'returned')),
  account text NOT NULL CHECK (account IN ('payer', 'payee')),
  amount_cents bigint NOT NULL,
  PRIMARY KEY (claim_id, step, account)
);

-- Read, then pay, kept for comparison: a status column that is read, and written after the bank has answered.
CREATE TABLE IF NOT EXISTS plain_checks (
  id text PRIMARY KEY,
  amount_cents bigint NOT NULL,
  status text NOT NULL DEFAULT 'open',
  booked_cents bigint NOT NULL DEFAULT 0,
  created_at timestamptz NOT NULL DEFAULT now()
);

-- The bank.
CREATE TABLE IF NOT EXISTS bank_transfers (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  check_id text NOT NULL,
  reference text UNIQUE,
  kind text NOT NULL,
  amount_cents bigint NOT NULL,
  refused boolean NOT NULL DEFAULT false,
  returned boolean NOT NULL DEFAULT false,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS bank_transfers_check ON bank_transfers (check_id);
