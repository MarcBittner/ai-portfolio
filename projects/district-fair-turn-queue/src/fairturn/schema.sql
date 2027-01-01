-- Run as the owner role, which cannot sign in. The application signs in as fairturn_app.
SET search_path = guarded;

CREATE FUNCTION current_district() RETURNS int LANGUAGE plpgsql STABLE AS $$
DECLARE chosen text := current_setting('app.district', true);
BEGIN
  IF chosen IS NULL OR chosen = '' THEN
    RAISE EXCEPTION 'no district set for this transaction' USING ERRCODE = '42501';
  END IF;
  RETURN chosen::int;
END $$;

CREATE TABLE run (
  id bigserial PRIMARY KEY,
  token text NOT NULL UNIQUE,
  setting text NOT NULL,
  status text NOT NULL DEFAULT 'waiting',
  created_at timestamptz NOT NULL DEFAULT now(),
  result jsonb
);

CREATE TABLE pupil (
  id bigserial,
  run_id bigint NOT NULL,
  district_id int NOT NULL,
  pupil_number bigint NOT NULL,
  full_name text NOT NULL,
  grade int NOT NULL
);

CREATE TABLE application (
  id bigserial,
  run_id bigint NOT NULL,
  district_id int NOT NULL,
  pupil_id bigint NOT NULL,
  client_key text NOT NULL,
  school text NOT NULL,
  received_at timestamptz NOT NULL DEFAULT clock_timestamp(),
  started_at timestamptz,
  confirmed_at timestamptz
);

CREATE TABLE confirmation (
  id bigserial,
  run_id bigint NOT NULL,
  district_id int NOT NULL,
  application_id bigint NOT NULL,
  message text NOT NULL,
  written_at timestamptz NOT NULL DEFAULT clock_timestamp()
);

-- The copy without protection: what the system looked like as one line for everybody.
CREATE TABLE bare.pupil (LIKE pupil INCLUDING DEFAULTS);
CREATE TABLE bare.application (LIKE application INCLUDING DEFAULTS);
CREATE TABLE bare.confirmation (LIKE confirmation INCLUDING DEFAULTS);
ALTER TABLE bare.pupil ADD PRIMARY KEY (id),
  ADD CONSTRAINT pupil_number_taken UNIQUE (run_id, pupil_number);
ALTER TABLE bare.application ADD PRIMARY KEY (id), ADD UNIQUE (run_id, client_key),
  ADD FOREIGN KEY (pupil_id) REFERENCES bare.pupil (id) ON DELETE CASCADE;
ALTER TABLE bare.confirmation ADD PRIMARY KEY (id), ADD UNIQUE (application_id);

-- Unique and foreign keys are checked without row security, so each one names the district.
ALTER TABLE pupil ADD PRIMARY KEY (id),
  ADD CONSTRAINT pupil_number_taken UNIQUE (run_id, district_id, pupil_number),
  ADD UNIQUE (run_id, district_id, id);
ALTER TABLE application ADD PRIMARY KEY (id),
  ADD UNIQUE (run_id, district_id, client_key),
  ADD UNIQUE (run_id, district_id, id),
  ADD FOREIGN KEY (run_id, district_id, pupil_id)
    REFERENCES pupil (run_id, district_id, id) ON DELETE CASCADE;
ALTER TABLE confirmation ADD PRIMARY KEY (id),
  ADD UNIQUE (application_id),
  ADD FOREIGN KEY (run_id, district_id, application_id)
    REFERENCES application (run_id, district_id, id) ON DELETE CASCADE;

ALTER TABLE pupil ENABLE ROW LEVEL SECURITY;
ALTER TABLE pupil FORCE ROW LEVEL SECURITY;
ALTER TABLE application ENABLE ROW LEVEL SECURITY;
ALTER TABLE application FORCE ROW LEVEL SECURITY;
ALTER TABLE confirmation ENABLE ROW LEVEL SECURITY;
ALTER TABLE confirmation FORCE ROW LEVEL SECURITY;
CREATE POLICY one_district ON pupil
  USING (district_id = guarded.current_district()) WITH CHECK (district_id = guarded.current_district());
CREATE POLICY one_district ON application
  USING (district_id = guarded.current_district()) WITH CHECK (district_id = guarded.current_district());
CREATE POLICY one_district ON confirmation
  USING (district_id = guarded.current_district()) WITH CHECK (district_id = guarded.current_district());

GRANT USAGE ON SCHEMA guarded, bare TO fairturn_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA guarded, bare TO fairturn_app;
GRANT USAGE ON ALL SEQUENCES IN SCHEMA guarded, bare TO fairturn_app;
