DROP TABLE IF EXISTS order_lines, orders, job_events, jobs, channel_menu, short_names, channels, items;

CREATE TABLE items (
  id int GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  pos_id text NOT NULL UNIQUE,
  category text NOT NULL,
  name text NOT NULL,
  price_cents int NOT NULL CHECK (price_cents > 0),
  available boolean NOT NULL DEFAULT true
);
CREATE TABLE channels (
  id int GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  name text NOT NULL,
  markup_pct int NOT NULL,
  name_limit int NOT NULL,
  rate_limited_tries int NOT NULL DEFAULT 0,
  published_hash text
);
CREATE TABLE short_names (
  channel_id int REFERENCES channels, item_id int REFERENCES items, name text NOT NULL,
  PRIMARY KEY (channel_id, item_id)
);
CREATE TABLE channel_menu (
  channel_id int REFERENCES channels, item_id int REFERENCES items,
  name text NOT NULL, price_cents int NOT NULL, available boolean NOT NULL,
  PRIMARY KEY (channel_id, item_id)
);
CREATE TABLE jobs (
  id int GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  channel_id int NOT NULL REFERENCES channels,
  status text NOT NULL DEFAULT 'queued' CHECK (status IN ('queued','retrying','done','unchanged','failed')),
  attempts int NOT NULL DEFAULT 0,
  run_after timestamptz NOT NULL DEFAULT now(),
  error text,
  item_id int REFERENCES items,
  created_at timestamptz NOT NULL DEFAULT now()
);
-- one waiting job per channel: a second publish joins it
CREATE UNIQUE INDEX jobs_waiting ON jobs (channel_id) WHERE status IN ('queued','retrying');
CREATE TABLE job_events (
  id int GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  job_id int NOT NULL REFERENCES jobs,
  at timestamptz NOT NULL DEFAULT now(),
  message text NOT NULL
);
CREATE TABLE orders (
  id int GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  channel_id int NOT NULL REFERENCES channels,
  external_id text NOT NULL,
  status text NOT NULL CHECK (status IN ('in_pos','rejected','cancelled')),
  error_code text,
  error text,
  item_id int REFERENCES items,
  note text,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (channel_id, external_id)
);
CREATE TABLE order_lines (
  order_id int NOT NULL REFERENCES orders, item_id int NOT NULL REFERENCES items,
  qty int NOT NULL CHECK (qty > 0), paid_cents int NOT NULL
);
