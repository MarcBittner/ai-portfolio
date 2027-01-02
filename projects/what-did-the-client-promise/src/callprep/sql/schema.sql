DROP SCHEMA IF EXISTS callprep CASCADE;
CREATE SCHEMA callprep;
SET search_path = callprep;

CREATE TABLE call (
    client_id text NOT NULL,
    call_id   text NOT NULL,
    held_on   date NOT NULL,
    PRIMARY KEY (client_id, call_id)
);

CREATE TABLE turn (
    client_id text NOT NULL,
    call_id   text NOT NULL,
    turn_no   int  NOT NULL,
    start_ms  int  NOT NULL,
    speaker   text NOT NULL,
    role      text NOT NULL CHECK (role IN ('coach', 'client')),
    text      text NOT NULL,
    PRIMARY KEY (client_id, call_id, turn_no),
    FOREIGN KEY (client_id, call_id) REFERENCES call
);

-- The copy of the client database (CRM). happened_at is the source's own time.
CREATE TABLE crm_row (
    client_id   text        NOT NULL,
    row_id      text        NOT NULL,
    kind        text        NOT NULL,
    happened_at timestamptz NOT NULL,
    text        text        NOT NULL,
    PRIMARY KEY (client_id, row_id)
);

-- Up to which point of the source's time every change is in.
CREATE TABLE sync_state (
    client_id     text PRIMARY KEY,
    covered_until timestamptz
);

-- A proof is a text quote with what stands before and after it. The key spans client, call and turn
-- because PostgreSQL's referential checks bypass row security.
CREATE TABLE proof (
    proof_id  bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    client_id text NOT NULL,
    call_id   text NOT NULL,
    turn_no   int  NOT NULL,
    exact     text NOT NULL,
    prefix    text NOT NULL,
    suffix    text NOT NULL,
    FOREIGN KEY (client_id, call_id, turn_no) REFERENCES turn (client_id, call_id, turn_no)
);

ALTER TABLE call       ENABLE ROW LEVEL SECURITY;
ALTER TABLE call       FORCE  ROW LEVEL SECURITY;
ALTER TABLE turn       ENABLE ROW LEVEL SECURITY;
ALTER TABLE turn       FORCE  ROW LEVEL SECURITY;
ALTER TABLE crm_row    ENABLE ROW LEVEL SECURITY;
ALTER TABLE crm_row    FORCE  ROW LEVEL SECURITY;
ALTER TABLE sync_state ENABLE ROW LEVEL SECURITY;
ALTER TABLE sync_state FORCE  ROW LEVEL SECURITY;
ALTER TABLE proof      ENABLE ROW LEVEL SECURITY;
ALTER TABLE proof      FORCE  ROW LEVEL SECURITY;

CREATE POLICY one_client ON call       USING (client_id = current_setting('app.client_id', true));
CREATE POLICY one_client ON turn       USING (client_id = current_setting('app.client_id', true));
CREATE POLICY one_client ON crm_row    USING (client_id = current_setting('app.client_id', true));
CREATE POLICY one_client ON sync_state USING (client_id = current_setting('app.client_id', true));
CREATE POLICY one_client ON proof      USING (client_id = current_setting('app.client_id', true));

-- The role the app signs in with owns nothing and cannot bypass row security.
DO $$ BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'coach_app') THEN
        CREATE ROLE coach_app LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS;
    END IF;
END $$;
ALTER ROLE coach_app SET search_path = callprep;
GRANT USAGE ON SCHEMA callprep TO coach_app;
GRANT SELECT ON call, turn, crm_row, sync_state, proof TO coach_app;
GRANT INSERT ON crm_row, proof TO coach_app;
GRANT UPDATE (text) ON turn TO coach_app;
GRANT UPDATE (covered_until) ON sync_state TO coach_app;
