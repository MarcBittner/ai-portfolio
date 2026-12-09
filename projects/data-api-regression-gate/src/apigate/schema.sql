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

CREATE FUNCTION current_org() RETURNS int LANGUAGE sql STABLE AS
$$ SELECT (nullif(current_setting('request.jwt.claims', true), '')::json ->> 'org_id')::int $$;

CREATE TABLE organizations (id int PRIMARY KEY, name text NOT NULL);
CREATE TABLE tickets (
  id int PRIMARY KEY,
  org_id int NOT NULL REFERENCES organizations,
  status text NOT NULL,
  priority int NOT NULL,
  subject text NOT NULL,
  created_at timestamptz NOT NULL
);
CREATE TABLE articles (id int PRIMARY KEY, title text NOT NULL, published bool NOT NULL);

INSERT INTO organizations SELECT g, 'Example Org ' || g FROM generate_series(1, 20) g;
INSERT INTO tickets
SELECT g, 1 + g % 20, (ARRAY['open','pending','closed'])[1 + (g / 20) % 3], 1 + (g / 7) % 4,
       'Ticket ' || g, timestamptz '2026-01-01' + g * interval '7 minutes'
FROM generate_series(1, 90000) g;
INSERT INTO articles SELECT g, 'Help article ' || g, g % 5 <> 0 FROM generate_series(1, 50) g;

CREATE INDEX tickets_org_created ON tickets (org_id, created_at DESC);

ALTER TABLE organizations ENABLE ROW LEVEL SECURITY;
ALTER TABLE tickets ENABLE ROW LEVEL SECURITY;
ALTER TABLE articles ENABLE ROW LEVEL SECURITY;
CREATE POLICY own_org ON organizations FOR SELECT TO agent USING (id = (SELECT current_org()));
CREATE POLICY own_tickets ON tickets FOR SELECT TO agent USING (org_id = (SELECT current_org()));
CREATE POLICY published_only ON articles FOR SELECT TO anon, agent USING (published);

GRANT SELECT ON organizations, tickets TO agent;
GRANT SELECT ON articles TO anon, agent;

RESET ROLE;
ANALYZE;
