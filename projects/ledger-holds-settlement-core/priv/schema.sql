-- The constraints the in-memory book enforces, written as the PostgreSQL schema they map to.
-- The demo keeps state in memory and does not execute this file.

CREATE TABLE accounts (
  id          text PRIMARY KEY,
  kind        text NOT NULL CHECK (kind IN ('customer', 'internal'))
);

CREATE TABLE transactions (
  id               bigserial PRIMARY KEY,
  idempotency_key  text NOT NULL UNIQUE,
  memo             text NOT NULL
);

CREATE TABLE entries (
  seq            bigserial PRIMARY KEY,
  transaction_id bigint  NOT NULL REFERENCES transactions (id),
  account_id     text    NOT NULL REFERENCES accounts (id),
  amount         bigint  NOT NULL CHECK (amount <> 0)
);

-- Append-only: no UPDATE, no DELETE.
CREATE FUNCTION entries_append_only() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN RAISE EXCEPTION 'entries are append-only'; END $$;
CREATE TRIGGER entries_no_change BEFORE UPDATE OR DELETE ON entries
  FOR EACH ROW EXECUTE FUNCTION entries_append_only();

-- Every transaction nets to zero, checked when the transaction commits.
CREATE FUNCTION transaction_nets_to_zero() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF (SELECT sum(amount) FROM entries WHERE transaction_id = NEW.transaction_id) <> 0 THEN
    RAISE EXCEPTION 'transaction % does not net to zero', NEW.transaction_id;
  END IF;
  RETURN NULL;
END $$;
CREATE CONSTRAINT TRIGGER entries_balanced AFTER INSERT ON entries
  DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION transaction_nets_to_zero();

CREATE TABLE holds (
  id          bigserial PRIMARY KEY,
  account_id  text   NOT NULL REFERENCES accounts (id),
  amount      bigint NOT NULL CHECK (amount > 0),
  captured    bigint NOT NULL DEFAULT 0,
  status      text   NOT NULL CHECK (status IN ('open', 'captured', 'released')),
  CHECK (captured >= 0 AND captured <= amount)
);

CREATE TABLE approvals (
  id         bigserial PRIMARY KEY,
  requester  text NOT NULL,
  approver   text,
  status     text NOT NULL CHECK (status IN ('pending', 'approved', 'rejected')),
  CHECK (approver IS NULL OR approver <> requester)
);

CREATE TABLE processed_events (event_id text PRIMARY KEY);
