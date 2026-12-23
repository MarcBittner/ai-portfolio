DROP SCHEMA IF EXISTS ref CASCADE;
DROP SCHEMA IF EXISTS approved CASCADE;
CREATE SCHEMA ref;
CREATE SCHEMA approved;

CREATE TABLE ref.drugs (
  ndc text PRIMARY KEY, brand text NOT NULL, generic text NOT NULL, strength text NOT NULL,
  form text NOT NULL, kind text NOT NULL);
CREATE TABLE ref.price_files (
  id serial PRIMARY KEY, name text NOT NULL, source text NOT NULL, price_type text NOT NULL,
  received date NOT NULL, rows_expected int NOT NULL, rows_read int NOT NULL, rows_loaded int NOT NULL);
CREATE TABLE ref.rejected_rows (file_id int NOT NULL REFERENCES ref.price_files, line int NOT NULL, ndc text, reason text NOT NULL);
CREATE TABLE ref.prices (
  ndc text NOT NULL REFERENCES ref.drugs, price_type text NOT NULL, unit_price numeric(12,2) NOT NULL CHECK (unit_price > 0),
  effective_date date NOT NULL, file_id int NOT NULL REFERENCES ref.price_files,
  PRIMARY KEY (ndc, price_type, effective_date));

CREATE VIEW approved.drugs AS SELECT ndc, brand, generic, strength, form, kind FROM ref.drugs;
CREATE VIEW approved.list_prices AS
  SELECT p.ndc, p.unit_price, p.effective_date, f.name AS source_file, f.source, f.received
  FROM ref.prices p JOIN ref.price_files f ON f.id = p.file_id WHERE p.price_type = 'list';
CREATE VIEW approved.net_prices AS
  SELECT p.ndc, p.unit_price, p.effective_date, f.name AS source_file, f.source, f.received
  FROM ref.prices p JOIN ref.price_files f ON f.id = p.file_id WHERE p.price_type = 'plan_net';
CREATE VIEW approved.price_files AS SELECT * FROM ref.price_files;
CREATE VIEW approved.rejected_rows AS SELECT * FROM ref.rejected_rows;

-- Roles are cluster-wide and survive the schema reset.
DO $$ BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'lookup_member_services') THEN CREATE ROLE lookup_member_services; END IF;
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'lookup_analyst') THEN CREATE ROLE lookup_analyst; END IF;
END $$;
GRANT lookup_member_services, lookup_analyst TO CURRENT_USER;
GRANT USAGE ON SCHEMA approved TO lookup_member_services, lookup_analyst;
GRANT SELECT ON approved.drugs, approved.list_prices TO lookup_member_services, lookup_analyst;
GRANT SELECT ON approved.net_prices, approved.price_files, approved.rejected_rows TO lookup_analyst;
