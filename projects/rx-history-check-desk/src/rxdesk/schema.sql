DROP TABLE IF EXISTS audit, prescriptions, fills, patients CASCADE;

CREATE TABLE patients (id int PRIMARY KEY, name text NOT NULL, born date NOT NULL);
CREATE TABLE fills (
  id serial PRIMARY KEY, patient_id int NOT NULL REFERENCES patients, drug text NOT NULL,
  drug_class text NOT NULL, strength_mg numeric NOT NULL, quantity int NOT NULL CHECK (quantity > 0),
  days_supply int NOT NULL CHECK (days_supply > 0), filled date NOT NULL, prescriber text NOT NULL,
  pharmacy text NOT NULL, source text NOT NULL);
CREATE TABLE prescriptions (
  id serial PRIMARY KEY, patient_id int NOT NULL REFERENCES patients, drug text NOT NULL,
  drug_class text NOT NULL, strength_mg numeric NOT NULL, quantity int NOT NULL, days_supply int NOT NULL,
  prescriber text NOT NULL, status text NOT NULL DEFAULT 'waiting' CHECK (status IN ('waiting','released','held')));
CREATE TABLE audit (
  id serial PRIMARY KEY, prescription_id int NOT NULL, at timestamptz NOT NULL DEFAULT now(),
  action text NOT NULL, detail text NOT NULL);

CREATE OR REPLACE FUNCTION audit_is_append_only() RETURNS trigger AS $$
BEGIN RAISE EXCEPTION 'the audit log is append only'; END $$ LANGUAGE plpgsql;
CREATE TRIGGER audit_no_change BEFORE UPDATE OR DELETE ON audit
  FOR EACH ROW EXECUTE FUNCTION audit_is_append_only();
