CREATE TABLE IF NOT EXISTS orders (
  id           text PRIMARY KEY,
  data         jsonb NOT NULL,
  status       text NOT NULL,
  exceptions   jsonb NOT NULL DEFAULT '[]',
  due_at       timestamptz NOT NULL,
  opened_at    timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS vendor_payloads (
  id            bigserial PRIMARY KEY,
  order_id      text NOT NULL,
  vendor        text NOT NULL,
  sha256        text NOT NULL,
  body          text NOT NULL,
  received_at   timestamptz NOT NULL DEFAULT now(),
  UNIQUE (order_id, vendor, sha256)
);

CREATE OR REPLACE FUNCTION payloads_are_immutable() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  RAISE EXCEPTION 'vendor payloads are immutable';
END $$;

CREATE OR REPLACE TRIGGER vendor_payloads_immutable
  BEFORE UPDATE OR DELETE ON vendor_payloads
  FOR EACH ROW EXECUTE FUNCTION payloads_are_immutable();

CREATE TABLE IF NOT EXISTS records (
  id          bigserial PRIMARY KEY,
  order_id    text,
  file_no     text NOT NULL,
  county      text NOT NULL,
  vendor      text NOT NULL,
  payload_id  bigint REFERENCES vendor_payloads (id),
  doc         jsonb NOT NULL
);
CREATE INDEX IF NOT EXISTS records_doc_gin ON records USING gin (doc jsonb_path_ops);

CREATE TABLE IF NOT EXISTS correlations (
  correlation_id  text PRIMARY KEY,
  order_id        text NOT NULL,
  vendor          text NOT NULL,
  ticket          text,
  status          text NOT NULL DEFAULT 'waiting',
  duplicates      integer NOT NULL DEFAULT 0,
  created_at      timestamptz NOT NULL DEFAULT now(),
  matched_at      timestamptz
);

CREATE TABLE IF NOT EXISTS events (
  id        bigserial PRIMARY KEY,
  order_id  text NOT NULL,
  at        timestamptz NOT NULL DEFAULT now(),
  text      text NOT NULL
);

CREATE TABLE IF NOT EXISTS notifications (
  order_id  text NOT NULL,
  kind      text NOT NULL,
  channel   text NOT NULL,
  status    text NOT NULL,
  at        timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (order_id, kind, channel)
);

CREATE TABLE IF NOT EXISTS invoices (
  order_id      text PRIMARY KEY,
  amount_cents  integer NOT NULL,
  status        text NOT NULL
);
