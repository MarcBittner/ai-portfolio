-- @release multi-currency ledger 1.0.0
-- Asked for: a column name that does not say cents, ahead of a second currency.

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
ALTER TABLE ledger_entry RENAME COLUMN amount_cents TO amount_minor;

-- @new   the release candidate
BEGIN;
INSERT OR IGNORE INTO ledger_entry (tenant_id, account_no, event_id, amount_minor)
  VALUES (:tenant_id, :account_no, :event_id, :amount_cents);
SKIP IF UNCHANGED;
UPDATE account SET balance_cents = balance_cents + :amount_cents
  WHERE tenant_id = :tenant_id AND account_no = :account_no;
INSERT INTO outbox (tenant_id, event_id) VALUES (:tenant_id, :event_id);
COMMIT;
ACK;

-- @rollback   runs after the last new instance stops
ALTER TABLE ledger_entry RENAME COLUMN amount_minor TO amount_cents;
