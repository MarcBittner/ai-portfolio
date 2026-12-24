-- @release deposit-posting 4.2.0, round 2
-- Review comments answered: key has the institution, history copied over, outbox is back.

-- @schema   production tables today
CREATE TABLE account (
  tenant_id TEXT NOT NULL,
  account_no TEXT NOT NULL,
  balance_cents INTEGER NOT NULL,
  PRIMARY KEY (tenant_id, account_no)
);
CREATE TABLE ledger_entry (
  entry_id INTEGER PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  account_no TEXT NOT NULL,
  event_id TEXT NOT NULL,
  amount_cents INTEGER NOT NULL
);
CREATE UNIQUE INDEX ledger_entry_once ON ledger_entry (tenant_id, event_id);
CREATE TABLE outbox (
  outbox_id INTEGER PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  event_id TEXT NOT NULL
);

-- @old   the version running now
BEGIN;
INSERT OR IGNORE INTO ledger_entry (tenant_id, account_no, event_id, amount_cents)
  VALUES (:tenant_id, :account_no, :event_id, :amount_cents);
SKIP IF UNCHANGED;
UPDATE account SET balance_cents = balance_cents + :amount_cents
  WHERE tenant_id = :tenant_id AND account_no = :account_no;
INSERT INTO outbox (tenant_id, event_id) VALUES (:tenant_id, :event_id);
COMMIT;
ACK;

-- @migrate   runs before the first new instance starts
CREATE TABLE processed_event (
  tenant_id TEXT NOT NULL,
  event_id TEXT NOT NULL,
  PRIMARY KEY (tenant_id, event_id)
);
INSERT INTO processed_event (tenant_id, event_id) SELECT tenant_id, event_id FROM ledger_entry;
DROP INDEX ledger_entry_once;

-- @new   the release candidate
BEGIN;
INSERT OR IGNORE INTO processed_event (tenant_id, event_id) VALUES (:tenant_id, :event_id);
SKIP IF UNCHANGED;
INSERT INTO ledger_entry (tenant_id, account_no, event_id, amount_cents)
  VALUES (:tenant_id, :account_no, :event_id, :amount_cents);
UPDATE account SET balance_cents = balance_cents + :amount_cents
  WHERE tenant_id = :tenant_id AND account_no = :account_no;
INSERT INTO outbox (tenant_id, event_id) VALUES (:tenant_id, :event_id);
COMMIT;
PUBLISH;
ACK;

-- @rollback   runs after the last new instance stops
CREATE UNIQUE INDEX ledger_entry_once ON ledger_entry (tenant_id, event_id);
DROP TABLE processed_event;
