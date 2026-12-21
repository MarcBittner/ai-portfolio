CREATE TABLE account (
  code VARCHAR(64) PRIMARY KEY,
  kind VARCHAR(12) NOT NULL CHECK (kind IN ('ASSET', 'LIABILITY'))
);
CREATE TABLE txn (
  id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  kind VARCHAR(16) NOT NULL,
  memo VARCHAR(200) NOT NULL,
  ref VARCHAR(64),
  reverses BIGINT UNIQUE REFERENCES txn (id),
  created TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL
);
CREATE TABLE entry (
  id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  txn_id BIGINT NOT NULL REFERENCES txn (id),
  account VARCHAR(64) NOT NULL REFERENCES account (code),
  amount_minor BIGINT NOT NULL CHECK (amount_minor <> 0),
  currency CHAR(3) DEFAULT 'USD' NOT NULL
);
CREATE INDEX entry_txn ON entry (txn_id);
CREATE INDEX entry_account ON entry (account);
CREATE SEQUENCE reimb_seq START WITH 1001;
CREATE TABLE reimbursement (
  id VARCHAR(12) PRIMARY KEY,
  employer_id VARCHAR(20) NOT NULL,
  member_id VARCHAR(20) NOT NULL,
  amount_minor BIGINT NOT NULL CHECK (amount_minor > 0),
  description VARCHAR(120) NOT NULL,
  state VARCHAR(12) NOT NULL,
  version INT NOT NULL
);
CREATE TABLE reimbursement_event (
  id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  reimbursement_id VARCHAR(12) NOT NULL REFERENCES reimbursement (id),
  from_state VARCHAR(12),
  to_state VARCHAR(12) NOT NULL,
  txn_id BIGINT REFERENCES txn (id)
);
CREATE TABLE idempotency (
  idem_key VARCHAR(80) PRIMARY KEY,
  fingerprint VARCHAR(64) NOT NULL,
  status INT NOT NULL,
  body VARCHAR(8000) NOT NULL
);
CREATE TABLE recon_break (
  run_day VARCHAR(10) NOT NULL,
  scenario VARCHAR(16) NOT NULL,
  ref VARCHAR(64) NOT NULL,
  kind VARCHAR(20) NOT NULL,
  expected_minor BIGINT NOT NULL,
  actual_minor BIGINT NOT NULL,
  PRIMARY KEY (run_day, scenario, ref, kind)
);
CREATE TRIGGER entry_append_only BEFORE UPDATE, DELETE ON entry FOR EACH ROW CALL "ledger.NoMutate"
