CREATE TABLE IF NOT EXISTS desk (
  id text PRIMARY KEY, version bigint NOT NULL, revision int NOT NULL, bulletin text NOT NULL,
  incoming text NOT NULL, ad_date date NOT NULL, last_used timestamptz NOT NULL DEFAULT now());
CREATE TABLE IF NOT EXISTS dealer (
  desk text NOT NULL REFERENCES desk ON DELETE CASCADE, id text NOT NULL, name text NOT NULL, city text NOT NULL, region text NOT NULL,
  mode text NOT NULL DEFAULT 'normal', last_result text NOT NULL DEFAULT '', PRIMARY KEY (desk, id));
CREATE TABLE IF NOT EXISTS vehicle (
  desk text NOT NULL, dealer text NOT NULL, stock text NOT NULL, vin text NOT NULL, year int NOT NULL, model text NOT NULL, trim text NOT NULL,
  msrp numeric(12,2) NOT NULL, price numeric(12,2) NOT NULL, gone boolean NOT NULL DEFAULT false,
  PRIMARY KEY (desk, dealer, stock), FOREIGN KEY (desk, dealer) REFERENCES dealer ON DELETE CASCADE);
-- What the desk last confirmed. Only an answer from the site changes it.
CREATE TABLE IF NOT EXISTS known_offer (
  desk text NOT NULL, dealer text NOT NULL, stock text NOT NULL, sheet text, last_price int, last_finance int, last_lease int,
  PRIMARY KEY (desk, dealer, stock), FOREIGN KEY (desk, dealer) REFERENCES dealer ON DELETE CASCADE);
-- The dealer sites' own storage. The desk reads and writes it over HTTP only.
CREATE TABLE IF NOT EXISTS site_offer (
  desk text NOT NULL, dealer text NOT NULL, stock text NOT NULL, version bigint NOT NULL, sheet text, writes int NOT NULL DEFAULT 1,
  PRIMARY KEY (desk, dealer, stock), FOREIGN KEY (desk, dealer) REFERENCES dealer ON DELETE CASCADE);
CREATE TABLE IF NOT EXISTS approval (
  desk text NOT NULL, dealer text NOT NULL, stock text NOT NULL, fingerprint text NOT NULL, reason text NOT NULL,
  PRIMARY KEY (desk, dealer, stock), FOREIGN KEY (desk, dealer) REFERENCES dealer ON DELETE CASCADE);
CREATE TABLE IF NOT EXISTS job (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, desk text NOT NULL, dealer text NOT NULL, stock text NOT NULL,
  version bigint NOT NULL, sheet text, state text NOT NULL,
  FOREIGN KEY (desk, dealer) REFERENCES dealer ON DELETE CASCADE);
CREATE INDEX IF NOT EXISTS job_open ON job (desk, dealer) WHERE state IN ('queued', 'sending', 'unconfirmed');
-- One vehicle can have only one write under way.
CREATE UNIQUE INDEX IF NOT EXISTS job_one_open ON job (desk, dealer, stock) WHERE state IN ('queued', 'sending', 'unconfirmed');
CREATE TABLE IF NOT EXISTS event (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, desk text NOT NULL REFERENCES desk ON DELETE CASCADE, at timestamptz NOT NULL DEFAULT now(), text text NOT NULL);
