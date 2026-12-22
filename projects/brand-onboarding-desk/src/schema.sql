DROP TABLE IF EXISTS sync_state, ad_spend, ad_campaigns, orders, products, drafts, activity;

CREATE TABLE products (
  id text PRIMARY KEY,
  title text NOT NULL,
  price_cents int NOT NULL,
  cost_cents int NOT NULL,
  stock int NOT NULL
);
CREATE TABLE orders (
  id text PRIMARY KEY,
  customer_id text NOT NULL,
  placed_at timestamptz NOT NULL,
  total_cents int NOT NULL,
  cost_cents int NOT NULL,
  utm_campaign text
);
CREATE INDEX ON orders (customer_id, placed_at);
CREATE TABLE ad_campaigns (
  platform text NOT NULL,
  id text NOT NULL,
  name text NOT NULL,
  link_url text NOT NULL,
  product_id text NOT NULL,
  status text NOT NULL,
  tagged_at timestamptz,
  PRIMARY KEY (platform, id)
);
CREATE TABLE ad_spend (
  platform text NOT NULL,
  campaign_id text NOT NULL,
  day date NOT NULL,
  cents int NOT NULL,
  PRIMARY KEY (platform, campaign_id, day),
  FOREIGN KEY (platform, campaign_id) REFERENCES ad_campaigns (platform, id)
);
CREATE TABLE sync_state (
  source text PRIMARY KEY,
  cursor text,
  done boolean NOT NULL DEFAULT false,
  retries int NOT NULL DEFAULT 0
);
CREATE TABLE drafts (
  id serial PRIMARY KEY,
  audience int NOT NULL,
  message text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE activity (
  id serial PRIMARY KEY,
  at timestamptz NOT NULL DEFAULT now(),
  text text NOT NULL
);
