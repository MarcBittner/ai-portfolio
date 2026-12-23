DROP TABLE IF EXISTS products, accounts, teams, usage_events, payments, credits, audit;
CREATE TABLE products (
  id text PRIMARY KEY, name text NOT NULL, unit text NOT NULL, unit_size bigint NOT NULL CHECK (unit_size > 0),
  price_micros bigint NOT NULL CHECK (price_micros >= 0), increment bigint NOT NULL CHECK (increment > 0),
  minimum bigint NOT NULL CHECK (minimum >= 0));
CREATE TABLE accounts (
  id text PRIMARY KEY, name text NOT NULL, plan text NOT NULL, budget_micros bigint NOT NULL,
  rate_per_second int NOT NULL, discount_pct int NOT NULL, commit_micros bigint NOT NULL, commit_start_day int NOT NULL);
CREATE TABLE teams (account_id text NOT NULL, team text NOT NULL, cap_micros bigint NOT NULL, PRIMARY KEY (account_id, team));
CREATE TABLE usage_events (
  account_id text NOT NULL, request_id text NOT NULL, team text NOT NULL, product_id text NOT NULL,
  quantity bigint NOT NULL, billed_quantity bigint NOT NULL, amount_micros bigint NOT NULL,
  at timestamptz NOT NULL DEFAULT now(), PRIMARY KEY (account_id, request_id));
CREATE TABLE payments (payment_id text PRIMARY KEY, account_id text NOT NULL, amount_micros bigint NOT NULL);
CREATE TABLE credits (payment_id text PRIMARY KEY, account_id text NOT NULL, amount_micros bigint NOT NULL);
CREATE TABLE audit (id bigserial PRIMARY KEY, at timestamptz NOT NULL DEFAULT now(), entry text NOT NULL);
