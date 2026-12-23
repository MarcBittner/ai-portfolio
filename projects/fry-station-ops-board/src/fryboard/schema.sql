DROP TABLE IF EXISTS rejects, batches, events, forecast, stores CASCADE;
CREATE TABLE stores (id text PRIMARY KEY, name text NOT NULL);
CREATE TABLE forecast (store_id text REFERENCES stores, hour int, baskets int NOT NULL, PRIMARY KEY (store_id, hour));
CREATE TABLE events (
  store_id text REFERENCES stores, message_id text, minute int NOT NULL,
  kind text NOT NULL, code text, item text, cook_seconds int,
  PRIMARY KEY (store_id, message_id));
CREATE INDEX events_by_minute ON events (store_id, kind, minute);
CREATE TABLE batches (id serial PRIMARY KEY, source text NOT NULL, accepted int, duplicates int, rejected int);
CREATE TABLE rejects (id serial PRIMARY KEY, store_id text, message_id text, reason text NOT NULL);
