CREATE TABLE brands (id text PRIMARY KEY, name text NOT NULL);

CREATE TABLE variants (
  sku          text PRIMARY KEY,
  brand_id     text NOT NULL REFERENCES brands,
  product      text NOT NULL,
  option_label text NOT NULL,
  price_cents  integer NOT NULL CHECK (price_cents > 0),
  stock        integer NOT NULL CHECK (stock >= 0),
  photo        text NOT NULL,
  revision     integer NOT NULL,
  UNIQUE (brand_id, product, option_label)
);

-- What a brand's store sent, unvalidated. The constraints live on variants.
CREATE TABLE brand_updates (
  id serial PRIMARY KEY,
  brand_id text NOT NULL,
  sku text NOT NULL,
  product text NOT NULL,
  option_label text NOT NULL,
  price_cents integer NOT NULL,
  stock integer NOT NULL,
  photo text NOT NULL,
  revision integer NOT NULL,
  status text NOT NULL DEFAULT 'new' CHECK (status IN ('new','applied','added','stale','rejected')),
  note text NOT NULL DEFAULT ''
);
CREATE INDEX brand_updates_waiting ON brand_updates (id) WHERE status = 'new';

CREATE TABLE shoppers (id text PRIMARY KEY, name text NOT NULL);

CREATE TABLE orders (
  id serial PRIMARY KEY,
  shopper_id text NOT NULL REFERENCES shoppers,
  idempotency_key text NOT NULL UNIQUE,
  request_hash text NOT NULL,
  status text NOT NULL CHECK (status IN ('pending','unknown','paid','declined','cancelled')),
  total_cents integer NOT NULL CHECK (total_cents > 0),
  credit_cents integer NOT NULL CHECK (credit_cents >= 0),
  card_cents integer NOT NULL CHECK (card_cents >= 0),
  card_refunded_cents integer NOT NULL DEFAULT 0 CHECK (card_refunded_cents BETWEEN 0 AND card_cents),
  created_at timestamptz NOT NULL DEFAULT now(),
  CHECK (credit_cents + card_cents = total_cents)
);
-- Reconciliation reads only unfinished orders, a small slice of the table.
CREATE INDEX orders_unfinished ON orders (id) WHERE status IN ('pending','unknown');

CREATE TABLE order_lines (
  id serial PRIMARY KEY,
  order_id integer NOT NULL REFERENCES orders,
  sku text NOT NULL REFERENCES variants,
  qty integer NOT NULL CHECK (qty > 0),
  unit_cents integer NOT NULL CHECK (unit_cents > 0),
  refunded_qty integer NOT NULL DEFAULT 0 CHECK (refunded_qty BETWEEN 0 AND qty)
);
CREATE INDEX order_lines_order ON order_lines (order_id);
CREATE INDEX order_lines_sku ON order_lines (sku);

CREATE TABLE refunds (
  idempotency_key text PRIMARY KEY,
  order_id integer NOT NULL REFERENCES orders,
  line_id integer NOT NULL REFERENCES order_lines,
  card_cents integer NOT NULL CHECK (card_cents >= 0),
  credit_cents integer NOT NULL CHECK (credit_cents >= 0)
);

CREATE TABLE accounts (
  id text PRIMARY KEY,
  label text NOT NULL,
  may_go_negative boolean NOT NULL DEFAULT false,
  balance_cents bigint NOT NULL DEFAULT 0,
  CONSTRAINT balance_not_negative CHECK (may_go_negative OR balance_cents >= 0)
);

CREATE TABLE ledger_txns (
  id serial PRIMARY KEY,
  order_id integer REFERENCES orders,
  kind text NOT NULL,
  UNIQUE (order_id, kind)
);

CREATE TABLE ledger_postings (
  id serial PRIMARY KEY,
  txn_id integer NOT NULL REFERENCES ledger_txns,
  account_id text NOT NULL REFERENCES accounts,
  amount_cents bigint NOT NULL CHECK (amount_cents <> 0)
);
CREATE INDEX ledger_postings_txn ON ledger_postings (txn_id);

CREATE FUNCTION apply_posting() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  UPDATE accounts SET balance_cents = balance_cents + NEW.amount_cents WHERE id = NEW.account_id;
  RETURN NEW;
END $$;
CREATE TRIGGER posting_applies AFTER INSERT ON ledger_postings FOR EACH ROW EXECUTE FUNCTION apply_posting();

CREATE FUNCTION txn_must_balance() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF (SELECT sum(amount_cents) FROM ledger_postings WHERE txn_id = NEW.txn_id) <> 0 THEN
    RAISE EXCEPTION 'ledger transaction % does not balance', NEW.txn_id;
  END IF;
  RETURN NULL;
END $$;
CREATE CONSTRAINT TRIGGER postings_balance AFTER INSERT ON ledger_postings
  DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION txn_must_balance();

CREATE FUNCTION append_only() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN RAISE EXCEPTION 'the ledger is append-only'; END $$;
CREATE TRIGGER postings_frozen BEFORE UPDATE OR DELETE ON ledger_postings FOR EACH ROW EXECUTE FUNCTION append_only();

-- Stands in for the payment provider's own records; the shop reads them only to reconcile.
CREATE TABLE processor_charges (
  idempotency_key text PRIMARY KEY,
  amount_cents integer NOT NULL CHECK (amount_cents > 0)
);
CREATE TABLE processor_refunds (
  idempotency_key text PRIMARY KEY,
  charge_key text NOT NULL REFERENCES processor_charges,
  amount_cents integer NOT NULL CHECK (amount_cents > 0)
);
