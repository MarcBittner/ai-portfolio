CREATE ROLE api_owner LOGIN;
CREATE ROLE authenticator LOGIN NOINHERIT;
CREATE ROLE anon NOLOGIN;
CREATE ROLE agent NOLOGIN;
GRANT anon, agent TO authenticator;
GRANT CREATE, USAGE ON SCHEMA public TO api_owner;
GRANT USAGE ON SCHEMA public TO anon, agent;
ALTER ROLE api_owner SET statement_timeout = '3s';
ALTER ROLE authenticator SET statement_timeout = '3s';

SET ROLE api_owner;

CREATE FUNCTION current_agency() RETURNS int LANGUAGE sql STABLE AS
$$ SELECT (nullif(current_setting('request.jwt.claims', true), '')::json ->> 'agency_id')::int $$;

CREATE TABLE agencies (id int PRIMARY KEY, name text NOT NULL);
CREATE TABLE quotes (
  id int PRIMARY KEY,
  agency_id int NOT NULL REFERENCES agencies,
  status text NOT NULL,
  risk_tier int NOT NULL,
  address text NOT NULL,
  base_premium numeric(10,2) NOT NULL,
  wind_load numeric(5,3) NOT NULL,
  created_at timestamptz NOT NULL
);
CREATE TABLE coverage_guides (id int PRIMARY KEY, title text NOT NULL, published bool NOT NULL);

INSERT INTO agencies SELECT g, 'Example Agency ' || g FROM generate_series(1, 20) g;
INSERT INTO quotes
SELECT g, 1 + g % 20, (ARRAY['draft','quoted','bound'])[1 + (g / 20) % 3], 1 + (g / 7) % 4,
       g || ' Example Street', 900 + (g * 37) % 2400 + ((g * 13) % 100) / 100.0,
       ((g * 17) % 250) / 1000.0, timestamptz '2026-01-01' + g * interval '7 minutes'
FROM generate_series(1, 90000) g;
INSERT INTO coverage_guides SELECT g, 'Coverage guide ' || g, g % 5 <> 0 FROM generate_series(1, 50) g;

CREATE INDEX quotes_agency_created ON quotes (agency_id, created_at DESC);

ALTER TABLE agencies ENABLE ROW LEVEL SECURITY;
ALTER TABLE quotes ENABLE ROW LEVEL SECURITY;
ALTER TABLE coverage_guides ENABLE ROW LEVEL SECURITY;
CREATE POLICY own_agency ON agencies FOR SELECT TO agent USING (id = (SELECT current_agency()));
CREATE POLICY own_quotes ON quotes FOR SELECT TO agent USING (agency_id = (SELECT current_agency()));
CREATE POLICY published_only ON coverage_guides FOR SELECT TO anon, agent USING (published);

GRANT SELECT ON agencies, quotes TO agent;
GRANT SELECT ON coverage_guides TO anon, agent;

RESET ROLE;
ANALYZE;
