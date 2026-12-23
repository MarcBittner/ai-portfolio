CREATE TABLE IF NOT EXISTS locations (
  id         serial PRIMARY KEY,
  name       text NOT NULL UNIQUE,
  kind       text NOT NULL CHECK (kind IN ('office', 'ship')),
  min_stock  int  NOT NULL DEFAULT 0 CHECK (min_stock >= 0)
);

CREATE TABLE IF NOT EXISTS transfers (
  id           serial PRIMARY KEY,
  from_id      int NOT NULL REFERENCES locations,
  to_id        int NOT NULL REFERENCES locations,
  status       text NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'received', 'short')),
  sent_by      text NOT NULL,
  dispatched_at timestamptz NOT NULL DEFAULT now(),
  received_at  timestamptz,
  CHECK (from_id <> to_id)
);

-- serial is the stock barcode on the sleeve, never a card number.
CREATE TABLE IF NOT EXISTS cards (
  serial      text PRIMARY KEY,
  status      text NOT NULL CHECK (status IN ('in_stock', 'in_transit', 'missing', 'destroyed')),
  location_id int REFERENCES locations,
  transfer_id int REFERENCES transfers,
  CHECK ((status = 'in_stock') = (location_id IS NOT NULL)),
  CHECK (status <> 'in_transit' OR transfer_id IS NOT NULL)
);
CREATE INDEX IF NOT EXISTS cards_location ON cards (location_id);

CREATE TABLE IF NOT EXISTS movements (
  id          bigserial PRIMARY KEY,
  serial      text NOT NULL REFERENCES cards,
  action      text NOT NULL CHECK (action IN ('received', 'dispatched', 'arrived', 'missing', 'destroyed')),
  from_id     int REFERENCES locations,
  to_id       int REFERENCES locations,
  transfer_id int REFERENCES transfers,
  actor       text NOT NULL,
  note        text,
  at          timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS movements_serial ON movements (serial);

CREATE OR REPLACE FUNCTION movements_append_only() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  RAISE EXCEPTION 'movement history is append only';
END $$;
CREATE OR REPLACE TRIGGER movements_no_change BEFORE UPDATE OR DELETE ON movements
  FOR EACH ROW EXECUTE FUNCTION movements_append_only();
