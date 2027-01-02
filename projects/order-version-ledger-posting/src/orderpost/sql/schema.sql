-- Money is whole cents, quantities are whole numbers. No column holds a floating number.
CREATE TABLE customer (id TEXT PRIMARY KEY, name TEXT NOT NULL, tax_bp INTEGER NOT NULL);

CREATE TABLE item (
  id TEXT PRIMARY KEY, name TEXT NOT NULL, stock_unit TEXT NOT NULL,
  unit_word TEXT NOT NULL, cost_cents INTEGER NOT NULL
);

-- One rule per item and unit: of two approvals at the same moment, the primary key lets one win.
CREATE TABLE unit_rule (
  item_id TEXT NOT NULL REFERENCES item (id), unit TEXT NOT NULL, version INTEGER NOT NULL,
  factor INTEGER NOT NULL CHECK (factor > 0),
  proposed_by TEXT NOT NULL, approved_by TEXT NOT NULL CHECK (approved_by <> proposed_by),
  valid_from TEXT NOT NULL,
  PRIMARY KEY (item_id, unit)
);

-- Every delivery, with its headers and whether the application has processed it.
CREATE TABLE inbox (
  id INTEGER PRIMARY KEY,
  message_id TEXT NOT NULL, tenant TEXT NOT NULL, accounting_entity TEXT NOT NULL, location TEXT NOT NULL,
  document_type TEXT NOT NULL, document_id TEXT NOT NULL, variation_id TEXT NOT NULL,
  received_at TEXT NOT NULL, body BLOB NOT NULL,
  processed INTEGER NOT NULL DEFAULT 0,
  state TEXT NOT NULL DEFAULT 'new'
    CHECK (state IN ('new', 'posted', 'entered', 'unchanged', 'repeat', 'older', 'waiting')),
  reason TEXT, detail TEXT, waits_for TEXT, tries INTEGER NOT NULL DEFAULT 0, next_try_at TEXT,
  sent_again INTEGER NOT NULL DEFAULT 0,
  taken_seq INTEGER NOT NULL DEFAULT 0  -- used by the comparison only
);

-- The version of each order that the ledger has taken, and what of it is billed.
CREATE TABLE order_state (
  id INTEGER PRIMARY KEY,
  tenant TEXT NOT NULL, accounting_entity TEXT NOT NULL, location TEXT NOT NULL,
  document_type TEXT NOT NULL, document_id TEXT NOT NULL, revision TEXT NOT NULL,
  variation_id INTEGER NOT NULL, content TEXT NOT NULL, customer_id TEXT NOT NULL,
  billed_net_cents INTEGER NOT NULL, billed_tax_cents INTEGER NOT NULL,
  UNIQUE (tenant, accounting_entity, location, document_type, document_id, revision)
);

CREATE TABLE line_state (
  order_state_id INTEGER NOT NULL REFERENCES order_state (id), line_no INTEGER NOT NULL,
  item_id TEXT NOT NULL, unit TEXT NOT NULL, price_cents INTEGER NOT NULL, shipped_qty INTEGER NOT NULL,
  PRIMARY KEY (order_state_id, line_no)
);

CREATE TABLE journal_entry (
  id INTEGER PRIMARY KEY,
  tenant TEXT NOT NULL, accounting_entity TEXT NOT NULL, location TEXT NOT NULL, order_id TEXT NOT NULL,
  variation_id INTEGER NOT NULL, inbox_id INTEGER NOT NULL, posted_at TEXT NOT NULL
);

-- Lines go in first and the entry closes them; the deferred key stops lines without an entry at commit.
CREATE TABLE journal_line (
  id INTEGER PRIMARY KEY,
  entry_id INTEGER NOT NULL REFERENCES journal_entry (id) DEFERRABLE INITIALLY DEFERRED,
  account TEXT NOT NULL,
  debit_cents INTEGER NOT NULL CHECK (typeof(debit_cents) = 'integer' AND debit_cents >= 0),
  credit_cents INTEGER NOT NULL CHECK (typeof(credit_cents) = 'integer' AND credit_cents >= 0),
  item_id TEXT, units INTEGER, rule_version INTEGER
);

CREATE TABLE outbox (id INTEGER PRIMARY KEY, inbox_id INTEGER NOT NULL, body TEXT NOT NULL);

-- What the other side says: the sales system's report and the warehouse's count of goods that left.
CREATE TABLE sales_report (order_id TEXT, location TEXT, billed_cents INTEGER, PRIMARY KEY (order_id, location));
CREATE TABLE warehouse_count (
  order_id TEXT, location TEXT, item_id TEXT, units_shipped INTEGER, PRIMARY KEY (order_id, location, item_id)
);
