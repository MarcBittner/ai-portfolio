DO $$ BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'rds_iam') THEN CREATE ROLE rds_iam NOLOGIN; END IF;
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'app_service') THEN CREATE ROLE app_service LOGIN IN ROLE rds_iam; END IF;
END $$;
DROP SCHEMA IF EXISTS clinical CASCADE;
CREATE SCHEMA clinical;
CREATE TABLE clinical.messages (message_id int PRIMARY KEY, tenant_id text NOT NULL, patient_id int, priority text, sent_at timestamptz, delivered_at timestamptz, body text);
CREATE TABLE clinical.escalations (escalation_id int PRIMARY KEY, tenant_id text NOT NULL, message_id int, level int, raised_at timestamptz);
CREATE TABLE clinical.patients (patient_id int PRIMARY KEY, tenant_id text NOT NULL, patient_name text, date_of_birth date);
CREATE TABLE clinical.billing_accounts (account_id int PRIMARY KEY, tenant_id text NOT NULL, card_last_four text);
WITH t(n, id) AS (VALUES (0, 'cedar-valley'), (1, 'harbor-point'), (2, 'north-ridge')),
     r AS (SELECT id, n * 100 + i AS k, i FROM t, generate_series(1, 6) i)
, a AS (INSERT INTO clinical.patients SELECT k, id, 'Made-up Patient ' || k, date '1960-01-01' + k * 37 FROM r)
, b AS (INSERT INTO clinical.messages SELECT k, id, k, CASE WHEN i % 3 = 0 THEN 'urgent' ELSE 'routine' END, timestamptz '2026-12-01 08:00Z' + i * interval '1 hour', timestamptz '2026-12-01 08:01Z' + i * interval '1 hour', 'made-up message ' || k FROM r)
, c AS (INSERT INTO clinical.escalations SELECT k, id, k, 1 + i % 2, timestamptz '2026-12-01 09:00Z' + i * interval '1 hour' FROM r WHERE i <= 3)
INSERT INTO clinical.billing_accounts SELECT k, id, lpad((k * 7 % 10000)::text, 4, '0') FROM r WHERE i <= 2;
GRANT USAGE ON SCHEMA clinical TO app_service;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA clinical TO app_service;
DO $$ DECLARE t text; BEGIN
  FOREACH t IN ARRAY ARRAY['messages', 'escalations', 'patients', 'billing_accounts'] LOOP
    EXECUTE format('ALTER TABLE clinical.%I ENABLE ROW LEVEL SECURITY', t);
    EXECUTE format('CREATE POLICY app_all ON clinical.%I TO app_service USING (true) WITH CHECK (true)', t);
  END LOOP;
END $$;
