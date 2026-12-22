DROP TABLE IF EXISTS case_events, incidents, webhook_events, pharmacy_inbox, delivery_attempts, prescriptions, idempotency_keys, cases, clinicians, partners, settings;

CREATE TABLE partners (id serial PRIMARY KEY, name text NOT NULL, api_key text NOT NULL UNIQUE);
CREATE TABLE clinicians (id serial PRIMARY KEY, name text NOT NULL, licensed_states char(2)[] NOT NULL);
CREATE TABLE settings (key text PRIMARY KEY, value text NOT NULL);

CREATE TABLE cases (
    id bigserial PRIMARY KEY,
    partner_id int NOT NULL REFERENCES partners,
    external_ref text NOT NULL,
    patient_ref text NOT NULL,
    state char(2) NOT NULL,
    category text NOT NULL,
    medication text NOT NULL,
    status text NOT NULL CHECK (status IN ('waiting_review', 'approved', 'completed')),
    clinician_id int REFERENCES clinicians,
    received_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (partner_id, external_ref)
);
-- Partial index: the queue reads only the small open slice of a table that keeps growing.
CREATE INDEX cases_waiting_idx ON cases (received_at, id) WHERE status = 'waiting_review';
CREATE INDEX cases_partner_idx ON cases (partner_id, id);

CREATE TABLE idempotency_keys (
    partner_id int NOT NULL REFERENCES partners,
    key text NOT NULL,
    request_hash char(64) NOT NULL,
    case_id bigint NOT NULL REFERENCES cases,
    PRIMARY KEY (partner_id, key)
);

CREATE TABLE prescriptions (
    id bigserial PRIMARY KEY,
    case_id bigint NOT NULL UNIQUE REFERENCES cases,
    message_id uuid NOT NULL UNIQUE,
    status text NOT NULL CHECK (status IN ('queued', 'retrying', 'sent', 'filled', 'shipped', 'rejected', 'needs_person')),
    attempts int NOT NULL DEFAULT 0,
    next_attempt_at timestamptz,
    last_error text
);
CREATE INDEX prescriptions_due_idx ON prescriptions (next_attempt_at) WHERE status = 'retrying';

CREATE TABLE delivery_attempts (
    id bigserial PRIMARY KEY,
    prescription_id bigint NOT NULL REFERENCES prescriptions,
    number int NOT NULL,
    outcome text NOT NULL,
    at timestamptz NOT NULL DEFAULT now()
);

-- The simulated pharmacy's own records, kept apart from ours.
CREATE TABLE pharmacy_inbox (message_id uuid PRIMARY KEY, times_received int NOT NULL DEFAULT 1);

CREATE TABLE webhook_events (
    event_id text PRIMARY KEY,
    prescription_id bigint NOT NULL REFERENCES prescriptions,
    type text NOT NULL,
    result text NOT NULL,
    at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE incidents (
    fingerprint text PRIMARY KEY,
    title text NOT NULL,
    occurrences int NOT NULL DEFAULT 1,
    last_case_id bigint NOT NULL,
    playbook text NOT NULL,
    first_seen timestamptz NOT NULL DEFAULT now(),
    last_seen timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE case_events (id bigserial PRIMARY KEY, case_id bigint NOT NULL REFERENCES cases, what text NOT NULL, at timestamptz NOT NULL DEFAULT now());
