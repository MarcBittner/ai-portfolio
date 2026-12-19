CREATE TABLE clinicians (
  id int PRIMARY KEY, practice_id int NOT NULL, name text NOT NULL, credential text NOT NULL, npi text NOT NULL
);
CREATE TABLE payers (
  code text PRIMARY KEY, name text NOT NULL
);
CREATE TABLE clients (
  id int PRIMARY KEY, clinician_id int NOT NULL REFERENCES clinicians, first_name text NOT NULL, last_name text NOT NULL,
  dob date NOT NULL, phone text NOT NULL, email text NOT NULL, address text NOT NULL, city text NOT NULL, zip text NOT NULL,
  member_id text NOT NULL, payer_code text NOT NULL, copay_cents int NOT NULL DEFAULT 2500
);
CREATE TABLE appointments (
  id int PRIMARY KEY, clinician_id int NOT NULL REFERENCES clinicians, client_id int NOT NULL REFERENCES clients,
  started_at timestamptz NOT NULL, ended_at timestamptz NOT NULL, crisis boolean NOT NULL DEFAULT false,
  interactive_reason text, transcript text, roster jsonb NOT NULL DEFAULT '{}'
);
CREATE TABLE notes (
  id serial PRIMARY KEY, appointment_id int NOT NULL UNIQUE REFERENCES appointments, status text NOT NULL DEFAULT 'draft'
    CHECK (status IN ('draft', 'signed')),
  body text NOT NULL, redacted_transcript text, token_map jsonb NOT NULL DEFAULT '{}', source text NOT NULL DEFAULT 'rules',
  content_sha256 text, signed_at timestamptz, signed_by text, updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE note_audit (
  id bigserial PRIMARY KEY, note_id int NOT NULL REFERENCES notes, at timestamptz NOT NULL DEFAULT now(),
  actor text NOT NULL, action text NOT NULL, detail text NOT NULL DEFAULT '', sha256 text
);
CREATE TABLE note_addenda (
  id serial PRIMARY KEY, note_id int NOT NULL REFERENCES notes, at timestamptz NOT NULL DEFAULT now(), author text NOT NULL, body text NOT NULL
);

CREATE FUNCTION notes_lock_signed() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF OLD.status = 'signed' THEN
    RAISE EXCEPTION 'note % is signed and locked; add an addendum instead', OLD.id USING ERRCODE = 'check_violation';
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER notes_lock BEFORE UPDATE OR DELETE ON notes FOR EACH ROW EXECUTE FUNCTION notes_lock_signed();

CREATE TABLE claims (
  id bigserial PRIMARY KEY, clinician_id int NOT NULL REFERENCES clinicians, client_id int REFERENCES clients,
  note_id int REFERENCES notes, idempotency_key text, request_sha256 text, ccn text NOT NULL UNIQUE,
  status text NOT NULL CHECK (status IN ('pending', 'submitted', 'paid', 'partial', 'denied')),
  payer_code text NOT NULL, billed_cents int NOT NULL, allowed_cents int, paid_cents int, patient_resp_cents int,
  denial_code text, denial_text text, source text NOT NULL DEFAULT 'app', submitted_at timestamptz, created_at timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX claims_idem ON claims (clinician_id, idempotency_key) WHERE idempotency_key IS NOT NULL;
CREATE UNIQUE INDEX claims_one_per_note ON claims (note_id) WHERE note_id IS NOT NULL;
CREATE INDEX claims_live ON claims (submitted_at DESC NULLS LAST, id DESC) WHERE source <> 'legacy_import';
CREATE TABLE claim_lines (
  claim_id bigint NOT NULL REFERENCES claims ON DELETE CASCADE, line_no int NOT NULL, cpt text NOT NULL, units int NOT NULL,
  charge_cents int NOT NULL, PRIMARY KEY (claim_id, line_no)
);
CREATE TABLE era_inbox (
  file_id text PRIMARY KEY, received_at timestamptz NOT NULL, payload jsonb NOT NULL
);
CREATE TABLE remittance_lines (
  file_id text NOT NULL, line_no int NOT NULL, ccn text NOT NULL, billed_cents int NOT NULL, allowed_cents int NOT NULL,
  paid_cents int NOT NULL, patient_resp_cents int NOT NULL, carc text, reason text, received_at timestamptz NOT NULL,
  PRIMARY KEY (file_id, line_no)
);
CREATE TABLE request_log (
  id bigserial PRIMARY KEY, ts timestamptz NOT NULL DEFAULT now(), trace_id text NOT NULL, method text NOT NULL, route text NOT NULL,
  path text NOT NULL, status int NOT NULL, ms double precision NOT NULL, index_state text NOT NULL, spans jsonb NOT NULL, error text
);
CREATE INDEX request_log_ts ON request_log (ts);
