DROP TABLE IF EXISTS deliveries, orders, members, campaigns, events, shoppers, products CASCADE;

CREATE TABLE products (
  id int PRIMARY KEY,
  name text NOT NULL,
  category text NOT NULL,
  price_usd numeric(8,2) NOT NULL
);
CREATE TABLE shoppers (
  id int PRIMARY KEY,
  name text NOT NULL,
  opted_in text[] NOT NULL
);
CREATE TABLE events (
  id serial PRIMARY KEY,
  shopper_id int NOT NULL REFERENCES shoppers,
  product_id int NOT NULL REFERENCES products,
  kind text NOT NULL CHECK (kind IN ('view','compare','cart','checkout')),
  at timestamptz NOT NULL
);
CREATE INDEX ON events (product_id, shopper_id);
CREATE TABLE campaigns (
  id serial PRIMARY KEY,
  category text NOT NULL,
  discount_pct int NOT NULL,
  settings jsonb NOT NULL,
  simulated boolean NOT NULL DEFAULT false,
  launched_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE members (
  campaign_id int NOT NULL REFERENCES campaigns ON DELETE CASCADE,
  shopper_id int NOT NULL REFERENCES shoppers,
  arm text NOT NULL CHECK (arm IN ('offer','holdout')),
  channel text NOT NULL,
  score int NOT NULL,
  price_usd numeric(8,2) NOT NULL,
  message text,
  PRIMARY KEY (campaign_id, shopper_id)
);
CREATE TABLE orders (
  shopify_id bigint PRIMARY KEY,
  shopper_id int NOT NULL REFERENCES shoppers,
  campaign_id int REFERENCES campaigns,
  total_usd numeric(10,2) NOT NULL,
  discount_usd numeric(10,2) NOT NULL,
  at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE deliveries (
  webhook_id text PRIMARY KEY,
  received_at timestamptz NOT NULL DEFAULT now()
);
