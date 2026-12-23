DROP TABLE IF EXISTS txn, fx_rate, rollup, signed_off, pending_change, sync_run CASCADE;
CREATE TABLE fx_rate (currency text, month text, usd_per_unit numeric(10,4) NOT NULL, PRIMARY KEY (currency, month));
CREATE TABLE txn (
  id text PRIMARY KEY, entity text NOT NULL, booked date NOT NULL, account text NOT NULL,
  memo text NOT NULL, amount numeric(14,2) NOT NULL, currency text NOT NULL);
CREATE TABLE rollup (entity text, month text, account text, usd numeric(16,2) NOT NULL,
  PRIMARY KEY (entity, month, account));
CREATE TABLE signed_off (month text PRIMARY KEY, usd numeric(16,2) NOT NULL);
CREATE TABLE pending_change (seq int PRIMARY KEY, kind text NOT NULL, txn_id text NOT NULL, booked date,
  entity text NOT NULL, account text, memo text NOT NULL, amount numeric(14,2), currency text);
CREATE TABLE sync_run (id serial PRIMARY KEY, method text NOT NULL, published boolean NOT NULL, summary text NOT NULL);
